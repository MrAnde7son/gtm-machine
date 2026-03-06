"""
Founder Briefing Agent

Generates a daily executive brief covering:
- Pipeline metrics and trajectory
- Top buying signals detected
- Experiment results and winners
- Competitor alerts
- Actions requiring founder approval
- Content performance
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from agents.base_agent import BaseAgent
from data_models.schemas import FounderBrief
from prompts.response_analysis import FOUNDER_BRIEF_PROMPT
from tools.outreach import slack


class FounderBriefingAgent(BaseAgent):
    """
    Compiles daily intelligence and sends a briefing to the founder.
    The only required touchpoint unless a meeting is booked.
    """

    name = "founder_briefing_agent"

    async def run(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """
        Input: { date, metrics, signals, experiments, competitor_alerts, pending_approvals }
        Output: { brief: FounderBrief, slack_sent: bool }
        """
        today = input_data.get("date", str(date.today()))
        metrics = input_data.get("metrics", {})
        signals = input_data.get("top_signals", [])
        experiments = input_data.get("experiments", [])
        competitor_alerts = input_data.get("competitor_alerts", [])
        pending_approvals = input_data.get("pending_approvals", [])
        content_stats = input_data.get("content_stats", {})

        self.log.info("founder_brief_generating", date=today)

        # Generate brief via LLM
        brief_text = await self.llm.acomplete(
            FOUNDER_BRIEF_PROMPT.format(
                date=today,
                period="last 24 hours",
                emails_sent=metrics.get("emails_sent", 0),
                reply_rate=metrics.get("reply_rate", 0.0),
                positive_replies=metrics.get("positive_replies", 0),
                meetings_booked=metrics.get("meetings_booked", 0),
                pipeline_added=metrics.get("pipeline_added", 0),
                top_signals="\n".join(f"- {s}" for s in signals[:5]),
                experiments="\n".join(f"- {e}" for e in experiments[:5]),
                competitor_alerts="\n".join(f"- {a}" for a in competitor_alerts[:3]),
                content_published=content_stats.get("published", 0),
                pending_approvals="\n".join(
                    f"- {a.get('description', '')}" for a in pending_approvals[:5]
                ),
            ),
            system="You are a growth-focused chief of staff briefing a busy founder.",
        )

        brief_data = self._safe_json_parse(brief_text)

        brief = FounderBrief(
            period=today,
            meetings_booked=metrics.get("meetings_booked", 0),
            emails_sent=metrics.get("emails_sent", 0),
            reply_rate=metrics.get("reply_rate", 0.0),
            positive_replies=metrics.get("positive_replies", 0),
            top_signals=signals[:5],
            experiments_concluded=[e for e in experiments if "concluded" in str(e).lower()],
            competitor_alerts=competitor_alerts[:3],
            actions_requiring_approval=pending_approvals[:5],
            recommended_decisions=brief_data.get("recommended_actions", []),
            content_published=content_stats.get("published", 0),
            summary=brief_data.get("full_brief", ""),
        )

        # Send to Slack
        slack_sent = False
        try:
            await slack.send_daily_brief(brief_data.get("full_brief", ""))
            slack_sent = True
        except Exception as e:
            self.log.error("slack_brief_failed", error=str(e))

        self.log.info("founder_brief_sent", date=today, slack_sent=slack_sent)

        return {
            "brief": brief.model_dump(),
            "slack_sent": slack_sent,
        }
