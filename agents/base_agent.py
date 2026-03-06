"""
Base agent class providing common infrastructure for all GTM agents:
- Structured logging
- LLM access
- Memory access
- Error handling
"""

from __future__ import annotations

import structlog
from abc import ABC, abstractmethod
from typing import Any

from tools.llm_client import LLMClient, llm
from tools.memory import VectorMemory, memory


class BaseAgent(ABC):
    """Abstract base for all GTM Machine agents."""

    name: str = "base_agent"

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        memory_store: VectorMemory | None = None,
    ):
        self.llm = llm_client or llm
        self.memory = memory_store or memory
        self.log = structlog.get_logger(agent=self.name)

    @abstractmethod
    async def run(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """Execute the agent's primary task."""
        ...

    def _safe_json_parse(self, text: str) -> dict[str, Any]:
        """Parse JSON from LLM response, handling markdown code blocks."""
        import json
        import re

        # Strip markdown code fences
        clean = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()

        # Find first { to handle preamble text
        start = clean.find("{")
        if start > 0:
            clean = clean[start:]

        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            self.log.warning("json_parse_failed", raw=text[:200])
            return {}
