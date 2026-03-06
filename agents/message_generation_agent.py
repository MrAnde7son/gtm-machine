"""
Message Generation Agent

Generates hyper-personalized outreach messages using:
- Account research data
- Contact persona
- Signal context
- Historical winning messages (from vector memory)
- A/B variant generation for experimentation
"""

from __future__ import annotations

import json
from typing import Any

from agents.base_agent import BaseAgent
from data_models.schemas import Message, OutreachChannel, MessageStatus, MessageVariant
from prompts.message_generation import (
    MESSAGE_GENERATION_SYSTEM,
    COLD_EMAIL_PROMPT,
    LINKEDIN_NOTE_PROMPT,
    LINKEDIN_MESSAGE_PROMPT,
    FOLLOW_UP_EMAIL_PROMPT,
    OBJECTION_HANDLER_PROMPT,
    COMPETITIVE_POSITIONING_PROMPT,
)
from config.settings import settings


class MessageGenerationAgent(BaseAgent):
    """
    Generates personalized multi-channel outreach messages with A/B variants.
    Retrieves winning message patterns from memory to guide generation.
    """

    name = "message_generation_agent"

    async def run(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """
        Input: { account, contact, signal, channel, sequence_step, playbook_id }
        Output: { messages: [Message dicts], selected_variant_id }
        """
        account = input_data["account"]
        contact = input_data["contact"]
        signal = input_data.get("signal", {})
        channel = OutreachChannel(input_data.get("channel", "email"))
        step = input_data.get("sequence_step", 1)
        competitor_context = input_data.get("competitor_context")

        self.log.info(
            "message_generation_start",
            account=account["name"],
            contact=f"{contact['first_name']} {contact['last_name']}",
            channel=channel,
            step=step,
        )

        # Retrieve historically successful messages for this context
        search_context = (
            f"{contact.get('title', '')} "
            f"{account.get('industry', '')} "
            f"{signal.get('signal_type', '')}"
        )
        winning_messages = await self.memory.get_best_messages(search_context, top_k=3)
        winning_examples = self._format_winning_messages(winning_messages)

        # Generate messages based on channel and step
        if channel == OutreachChannel.EMAIL and step == 1:
            messages = await self._generate_cold_email(
                account, contact, signal, winning_examples, competitor_context
            )
        elif channel == OutreachChannel.EMAIL and step > 1:
            messages = await self._generate_followup_email(
                account, contact, signal, step, input_data.get("previous_messages", [])
            )
        elif channel == OutreachChannel.LINKEDIN_CONNECT:
            messages = await self._generate_linkedin_note(account, contact, signal)
        elif channel == OutreachChannel.LINKEDIN_MESSAGE:
            messages = await self._generate_linkedin_message(account, contact)
        else:
            messages = await self._generate_cold_email(
                account, contact, signal, winning_examples, competitor_context
            )

        # Determine if human approval is required
        for msg in messages:
            msg.requires_human_approval = (
                msg.personalization_score < 0.7 or
                step == 1 and msg.personalization_score < settings.outbound.require_approval_above_score
            )

        self.log.info("message_generation_complete", variants=len(messages))

        return {
            "messages": [m.model_dump() for m in messages],
            "recommended_variant_id": messages[0].variant_id if messages else None,
        }

    async def _generate_cold_email(
        self,
        account: dict,
        contact: dict,
        signal: dict,
        winning_examples: str,
        competitor_context: dict | None,
    ) -> list[Message]:
        """Generate 3 A/B variants for a cold email."""

        if competitor_context:
            prompt = COMPETITIVE_POSITIONING_PROMPT.format(
                competitor_name=competitor_context.get("competitor_name", ""),
                competitor_weaknesses="\n".join(competitor_context.get("weaknesses", [])),
                g2_complaints="\n".join(competitor_context.get("g2_complaints", [])),
                our_differentiators=competitor_context.get("differentiators", ""),
                first_name=contact["first_name"],
                title=contact.get("title", ""),
                company_name=account["name"],
            )
        else:
            prompt = COLD_EMAIL_PROMPT.format(
                first_name=contact["first_name"],
                last_name=contact["last_name"],
                title=contact.get("title", ""),
                company_name=account["name"],
                signal_description=signal.get("description", ""),
                pain_points="\n".join(account.get("pain_points", [])),
                our_value_prop=self._get_value_prop(),
                outreach_angle=account.get("metadata", {}).get("outreach_angle", ""),
                personalization_data=json.dumps({
                    "recent_news": account.get("recent_news", [])[:2],
                    "job_postings": account.get("job_postings", [])[:3],
                    "persona": contact.get("persona_summary", ""),
                }),
                similar_winning_messages=winning_examples,
            )

        result_text = await self.llm.acomplete(prompt, system=MESSAGE_GENERATION_SYSTEM)
        result = self._safe_json_parse(result_text)

        messages = []
        for variant_data in result.get("variants", []):
            msg = Message(
                account_id=account["id"],
                contact_id=contact["id"],
                signal_id=signal.get("id"),
                channel=OutreachChannel.EMAIL,
                sequence_step=1,
                variant_id=variant_data.get("variant_id", f"v{len(messages)+1}"),
                subject=variant_data.get("subject", ""),
                body=variant_data.get("body", ""),
                personalization_score=variant_data.get("personalization_score", 0.7),
                status=MessageStatus.DRAFT,
                personalization_tokens={
                    "first_name": contact["first_name"],
                    "company_name": account["name"],
                    "signal": signal.get("title", ""),
                },
                metadata={
                    "hook_style": variant_data.get("hook_style", ""),
                    "cta": variant_data.get("cta", ""),
                    "word_count": variant_data.get("word_count", 0),
                    "variant_label": variant_data.get("label", "A"),
                },
            )
            messages.append(msg)

        return messages

    async def _generate_followup_email(
        self,
        account: dict,
        contact: dict,
        signal: dict,
        step: int,
        previous_messages: list[dict],
    ) -> list[Message]:
        """Generate a follow-up email for a sequence."""
        prev = previous_messages[-1] if previous_messages else {}
        prompt = FOLLOW_UP_EMAIL_PROMPT.format(
            original_subject=prev.get("subject", ""),
            original_body=prev.get("body", ""),
            first_name=contact["first_name"],
            title=contact.get("title", ""),
            company_name=account["name"],
            days_elapsed=prev.get("days_elapsed", 3),
            new_signals=signal.get("description", "No new signals"),
            step_number=step,
            total_steps=4,
        )
        result_text = await self.llm.acomplete(prompt, system=MESSAGE_GENERATION_SYSTEM)
        result = self._safe_json_parse(result_text)

        return [Message(
            account_id=account["id"],
            contact_id=contact["id"],
            channel=OutreachChannel.EMAIL,
            sequence_step=step,
            subject=result.get("subject", f"Re: {prev.get('subject', '')}"),
            body=result.get("body", ""),
            personalization_score=0.65,
            status=MessageStatus.DRAFT,
        )]

    async def _generate_linkedin_note(
        self, account: dict, contact: dict, signal: dict
    ) -> list[Message]:
        """Generate a LinkedIn connection request note."""
        prompt = LINKEDIN_NOTE_PROMPT.format(
            first_name=contact["first_name"],
            title=contact.get("title", ""),
            company_name=account["name"],
            signal_description=signal.get("description", ""),
            outreach_angle=account.get("metadata", {}).get("outreach_angle", ""),
            shared_context="",
        )
        result_text = await self.llm.acomplete(prompt, system=MESSAGE_GENERATION_SYSTEM)
        result = self._safe_json_parse(result_text)

        return [Message(
            account_id=account["id"],
            contact_id=contact["id"],
            channel=OutreachChannel.LINKEDIN_CONNECT,
            sequence_step=1,
            body=result.get("note", ""),
            personalization_score=0.75,
            status=MessageStatus.DRAFT,
        )]

    async def _generate_linkedin_message(
        self, account: dict, contact: dict
    ) -> list[Message]:
        """Generate a LinkedIn message to an existing connection."""
        prompt = LINKEDIN_MESSAGE_PROMPT.format(
            first_name=contact["first_name"],
            title=contact.get("title", ""),
            company_name=account["name"],
            recent_posts="\n".join(contact.get("recent_posts", [])),
            company_context=account.get("research_summary", ""),
            our_value_prop=self._get_value_prop(),
            pain_area=account.get("pain_points", ["security operations"])[0],
        )
        result_text = await self.llm.acomplete(prompt, system=MESSAGE_GENERATION_SYSTEM)
        result = self._safe_json_parse(result_text)

        return [Message(
            account_id=account["id"],
            contact_id=contact["id"],
            channel=OutreachChannel.LINKEDIN_MESSAGE,
            sequence_step=1,
            body=result.get("message", ""),
            personalization_score=0.8,
            status=MessageStatus.DRAFT,
        )]

    def _get_value_prop(self) -> str:
        """Return our product's value proposition (configurable)."""
        return (
            "We help security teams automate compliance workflows, "
            "cutting audit prep time by 70% without additional headcount."
        )

    def _format_winning_messages(self, winning_messages: list[dict]) -> str:
        if not winning_messages:
            return "No historical examples available yet."
        formatted = []
        for wm in winning_messages:
            content = wm.get("content", "")
            stats = wm.get("metadata", {})
            formatted.append(
                f"Example (reply_rate={stats.get('reply_rate', '?')}%):\n{content[:300]}"
            )
        return "\n\n".join(formatted)
