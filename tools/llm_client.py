"""
Anthropic LLM client wrapper with structured output support,
retry logic, and token tracking.
"""

from __future__ import annotations

import json
import structlog
from typing import Any, TypeVar
from tenacity import retry, stop_after_attempt, wait_exponential

import anthropic
from pydantic import BaseModel

from config.settings import settings

log = structlog.get_logger()

T = TypeVar("T", bound=BaseModel)


class LLMClient:
    """Thin wrapper around the Anthropic client."""

    def __init__(self):
        self._client = anthropic.Anthropic(api_key=settings.anthropic.api_key)
        self._async_client = anthropic.AsyncAnthropic(api_key=settings.anthropic.api_key)

    # ------------------------------------------------------------------
    # Synchronous helpers
    # ------------------------------------------------------------------

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def complete(
        self,
        prompt: str,
        system: str = "",
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float = 0.3,
    ) -> str:
        """Run a simple text completion and return the response string."""
        model = model or settings.anthropic.primary_model
        max_tokens = max_tokens or settings.anthropic.max_tokens

        response = self._client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text
        log.debug("llm_complete", model=model, input_tokens=response.usage.input_tokens,
                  output_tokens=response.usage.output_tokens)
        return text

    def complete_structured(
        self,
        prompt: str,
        output_schema: type[T],
        system: str = "",
        model: str | None = None,
    ) -> T:
        """
        Request a JSON-structured response matching a Pydantic model.
        Uses tool_use for guaranteed schema adherence.
        """
        model = model or settings.anthropic.primary_model
        schema = output_schema.model_json_schema()
        tool = {
            "name": "structured_output",
            "description": "Return structured data matching the provided schema",
            "input_schema": schema,
        }

        response = self._client.messages.create(
            model=model,
            max_tokens=settings.anthropic.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            tools=[tool],
            tool_choice={"type": "tool", "name": "structured_output"},
        )

        for block in response.content:
            if block.type == "tool_use" and block.name == "structured_output":
                return output_schema.model_validate(block.input)

        raise ValueError("Structured output tool not called in response")

    # ------------------------------------------------------------------
    # Async helpers
    # ------------------------------------------------------------------

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def acomplete(
        self,
        prompt: str,
        system: str = "",
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float = 0.3,
    ) -> str:
        model = model or settings.anthropic.primary_model
        max_tokens = max_tokens or settings.anthropic.max_tokens

        response = await self._async_client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text

    async def acomplete_structured(
        self,
        prompt: str,
        output_schema: type[T],
        system: str = "",
        model: str | None = None,
    ) -> T:
        model = model or settings.anthropic.primary_model
        schema = output_schema.model_json_schema()
        tool = {
            "name": "structured_output",
            "description": "Return structured data matching the provided schema",
            "input_schema": schema,
        }

        response = await self._async_client.messages.create(
            model=model,
            max_tokens=settings.anthropic.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            tools=[tool],
            tool_choice={"type": "tool", "name": "structured_output"},
        )

        for block in response.content:
            if block.type == "tool_use" and block.name == "structured_output":
                return output_schema.model_validate(block.input)

        raise ValueError("Structured output tool not called in response")

    def fast_classify(self, text: str, prompt: str) -> str:
        """Use the fast/cheap model for classification tasks."""
        return self.complete(
            prompt=f"{prompt}\n\nText to classify:\n{text}",
            model=settings.anthropic.fast_model,
            max_tokens=256,
        )


# Singleton
llm = LLMClient()
