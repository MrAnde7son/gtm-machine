"""
Response Analysis Agent

Processes all incoming replies to:
- Classify sentiment and intent
- Extract objections and buying signals
- Determine next best action
- Feed learnings back to the learning loop
- Auto-handle routine replies; escalate to founder when needed
"""

from __future__ import annotations

from typing import Any

from agents.base_agent import BaseAgent
from data_models.schemas import ResponseAnalysis, ReplyClassification, Message, MessageStatus
from prompts.response_analysis import RESPONSE_CLASSIFICATION_PROMPT
from tools.outreach import slack
from config.settings import settings


AUTO_HANDLE_CLASSIFICATIONS = {
    ReplyClassification.OUT_OF_OFFICE,
    ReplyClassification.UNSUBSCRIBE,
    ReplyClassification.NEGATIVE,
}

NEEDS_HUMAN_CLASSIFICATIONS = {
    ReplyClassification.MEETING_REQUEST,
    ReplyClassification.POSITIVE,
    ReplyClassification.REFERRAL,
}


class ResponseAnalysisAgent(BaseAgent):
    """
    Analyzes incoming replies and orchestrates appropriate follow-up actions.
    """

    name = "response_analysis_agent"

    async def run(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """
        Input: { message, reply_text, contact, account }
        Output: { analysis: ResponseAnalysis, action_taken, next_step }
        """
        message = input_data["message"]
        reply_text = input_data["reply_text"]
        contact = input_data["contact"]
        account = input_data["account"]

        self.log.info(
            "response_analysis_start",
            message_id=message["id"],
            contact=f"{contact['first_name']} {contact['last_name']}",
        )

        # Classify the reply
        classification_text = await self.llm.acomplete(
            RESPONSE_CLASSIFICATION_PROMPT.format(
                original_email=f"Subject: {message.get('subject', '')}\n\n{message.get('body', '')}",
                reply_text=reply_text,
            ),
            system="You are an expert B2B sales response analyst.",
            model=settings.anthropic.primary_model,
        )
        classification = self._safe_json_parse(classification_text)

        analysis = ResponseAnalysis(
            message_id=message["id"],
            contact_id=contact["id"],
            account_id=account["id"],
            raw_reply=reply_text,
            classification=ReplyClassification(
                classification.get("classification", "negative")
            ),
            sentiment_score=classification.get("sentiment_score", 0.0),
            objections=classification.get("objections", []),
            intent_signals=classification.get("buying_signals", []),
            recommended_action=classification.get("recommended_action", ""),
            requires_human=classification.get("requires_human", False),
            follow_up_message=classification.get("suggested_follow_up", ""),
        )

        # Take action based on classification
        action_taken = await self._take_action(analysis, contact, account, message)

        # Store learning signal in vector memory
        if analysis.classification in (ReplyClassification.POSITIVE, ReplyClassification.MEETING_REQUEST):
            await self.memory.store_winning_message(
                message_id=message["id"],
                body=message.get("body", ""),
                context=f"{contact.get('title', '')} {account.get('industry', '')}",
                stats={
                    "classification": analysis.classification.value,
                    "sentiment_score": analysis.sentiment_score,
                },
            )

        self.log.info(
            "response_analysis_complete",
            classification=analysis.classification.value,
            requires_human=analysis.requires_human,
            action=action_taken,
        )

        return {
            "analysis": analysis.model_dump(),
            "action_taken": action_taken,
            "classification": analysis.classification.value,
            "requires_human": analysis.requires_human,
            "key_learning": classification.get("key_learning", ""),
        }

    async def _take_action(
        self,
        analysis: ResponseAnalysis,
        contact: dict,
        account: dict,
        original_message: dict,
    ) -> str:
        """Route reply to appropriate action handler."""

        if analysis.classification in NEEDS_HUMAN_CLASSIFICATIONS:
            # Notify founder immediately
            await slack.notify_founder(
                subject=f"🎯 {analysis.classification.value.replace('_', ' ').title()}: {contact['first_name']} @ {account['name']}",
                body=(
                    f"*Contact:* {contact['first_name']} {contact['last_name']}, "
                    f"{contact.get('title', '')} @ {account['name']}\n"
                    f"*Classification:* {analysis.classification.value}\n"
                    f"*Sentiment:* {analysis.sentiment_score:.2f}\n\n"
                    f"*Their reply:*\n>{analysis.raw_reply}\n\n"
                    f"*Recommended next step:*\n{analysis.recommended_action}"
                ),
            )
            return "founder_notified"

        elif analysis.classification == ReplyClassification.UNSUBSCRIBE:
            return "marked_unsubscribed"

        elif analysis.classification == ReplyClassification.OUT_OF_OFFICE:
            return "ooo_follow_up_scheduled"

        elif analysis.classification in (
            ReplyClassification.OBJECTION_PRICE,
            ReplyClassification.OBJECTION_TIMING,
            ReplyClassification.OBJECTION_COMPETITION,
            ReplyClassification.OBJECTION_NO_NEED,
        ):
            # Auto-generate objection handler for human review
            from prompts.message_generation import OBJECTION_HANDLER_PROMPT
            handler_text = await self.llm.acomplete(
                OBJECTION_HANDLER_PROMPT.format(
                    objection_text=analysis.raw_reply,
                    objection_type=analysis.classification.value,
                    first_name=contact["first_name"],
                    title=contact.get("title", ""),
                    company_name=account["name"],
                    conversation_context=original_message.get("body", ""),
                ),
                system="You are an elite B2B sales copywriter handling objections.",
            )
            handler = self._safe_json_parse(handler_text)

            await slack.notify_founder(
                subject=f"Objection from {contact['first_name']} @ {account['name']}",
                body=(
                    f"*Objection type:* {analysis.classification.value}\n"
                    f"*Their message:* {analysis.raw_reply}\n\n"
                    f"*Suggested reply:*\n{handler.get('reply', '')}"
                ),
            )
            return "objection_handler_generated"

        elif analysis.classification == ReplyClassification.REFERRAL:
            await slack.notify_founder(
                subject=f"Referral from {contact['first_name']} @ {account['name']}",
                body=f"They referred us to someone else.\n\n{analysis.raw_reply}",
            )
            return "referral_logged"

        return "no_action_required"
