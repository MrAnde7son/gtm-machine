"""
Outbound execution tools:
- Smartlead for email sequencing
- LinkedIn outreach via API / cookie-based automation
- Slack notifications for human approval gates
"""

from __future__ import annotations

import json
import structlog
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings
from data_models.schemas import Message, OutreachChannel

log = structlog.get_logger()


class SmartleadClient:
    """
    Integration with Smartlead.ai for managing cold email campaigns,
    sequences, and deliverability.
    """

    def __init__(self):
        self.api_key = settings.smartlead.api_key
        self.base_url = settings.smartlead.base_url
        self._client = httpx.AsyncClient(timeout=30)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def _req(self, method: str, path: str, **kwargs) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        resp = await self._client.request(
            method, url, params={"api_key": self.api_key}, **kwargs
        )
        resp.raise_for_status()
        return resp.json()

    async def create_campaign(
        self, name: str, from_name: str, from_email: str
    ) -> str:
        """Create a new Smartlead campaign. Returns campaign ID."""
        result = await self._req(
            "POST",
            "/campaigns/create",
            json={
                "name": name,
                "client_id": 0,
                "timezone": "America/New_York",
                "track_settings": ["DONT_TRACK_EMAIL_OPEN", "DONT_TRACK_LINK_CLICK"],
                "scheduler_cron_value": {
                    "timezone": "America/New_York",
                    "days_of_the_week": [1, 2, 3, 4, 5],
                    "start_hour": "08:00",
                    "end_hour": "18:00",
                    "min_time_btw_emails": 10,
                    "max_new_leads_per_day": settings.outbound.daily_email_cap,
                },
                "from_name": from_name,
                "from_email": from_email,
            },
        )
        return str(result["id"])

    async def add_sequence(
        self,
        campaign_id: str,
        sequences: list[dict[str, Any]],
    ) -> None:
        """Add email sequence steps to a campaign."""
        await self._req(
            "POST",
            f"/campaigns/{campaign_id}/sequences",
            json={"sequences": sequences},
        )

    async def add_lead(
        self,
        campaign_id: str,
        email: str,
        first_name: str,
        last_name: str,
        variables: dict[str, str],
    ) -> None:
        """Add a lead to a Smartlead campaign."""
        await self._req(
            "POST",
            f"/campaigns/{campaign_id}/leads",
            json={
                "lead_list": [{
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    **variables,
                }]
            },
        )

    async def get_campaign_stats(self, campaign_id: str) -> dict[str, Any]:
        return await self._req("GET", f"/campaigns/{campaign_id}/stats")

    async def pause_campaign(self, campaign_id: str) -> None:
        await self._req("POST", f"/campaigns/{campaign_id}/pause")

    async def resume_campaign(self, campaign_id: str) -> None:
        await self._req("POST", f"/campaigns/{campaign_id}/resume")

    async def close(self):
        await self._client.aclose()


class LinkedInOutreach:
    """
    LinkedIn outreach using the LinkedIn API or cookie-based approach.
    Respects daily limits strictly to avoid account restrictions.
    """

    def __init__(self):
        self.li_at = settings.linkedin.li_at_cookie
        self.csrf = settings.linkedin.csrf_token
        self._client = httpx.AsyncClient(
            headers={
                "cookie": f"li_at={self.li_at}; JSESSIONID={self.csrf}",
                "csrf-token": self.csrf,
                "User-Agent": "Mozilla/5.0",
            },
            timeout=30,
        )
        self._sent_today = 0

    async def send_connection_request(
        self, linkedin_id: str, message: str | None = None
    ) -> bool:
        """Send a connection request, optionally with a note."""
        if self._sent_today >= settings.outbound.daily_linkedin_cap:
            log.warning("linkedin_daily_cap_reached")
            return False

        payload: dict[str, Any] = {
            "trackingId": "",
            "invitations": [],
            "excludeInvitations": [],
            "invitee": {
                "com.linkedin.voyager.growth.invitation.InviteeProfile": {
                    "profileId": linkedin_id
                }
            },
        }
        if message:
            payload["message"] = message

        try:
            resp = await self._client.post(
                "https://www.linkedin.com/voyager/api/growth/normInvitations",
                json=payload,
            )
            success = resp.status_code in (200, 201)
            if success:
                self._sent_today += 1
            return success
        except Exception as e:
            log.error("linkedin_connection_failed", error=str(e))
            return False

    async def send_message(self, conversation_id: str, body: str) -> bool:
        """Send a LinkedIn message in an existing conversation."""
        if self._sent_today >= settings.outbound.daily_linkedin_cap:
            log.warning("linkedin_daily_cap_reached")
            return False

        try:
            resp = await self._client.post(
                "https://www.linkedin.com/voyager/api/messaging/conversations",
                json={
                    "keyVersion": "LEGACY_INBOX",
                    "conversationId": conversation_id,
                    "message": {
                        "body": {
                            "text": body,
                        },
                        "renderContentUnions": [],
                    },
                },
            )
            success = resp.status_code in (200, 201)
            if success:
                self._sent_today += 1
            return success
        except Exception as e:
            log.error("linkedin_message_failed", error=str(e))
            return False

    async def close(self):
        await self._client.aclose()


class SlackNotifier:
    """
    Sends notifications and approval requests to the founder via Slack.
    Implements human-in-the-loop gates for sensitive actions.
    """

    def __init__(self):
        self.token = settings.slack.bot_token
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=30,
        )

    async def send_message(self, channel: str, text: str, blocks: list | None = None) -> None:
        payload: dict[str, Any] = {"channel": channel, "text": text}
        if blocks:
            payload["blocks"] = blocks
        await self._client.post("https://slack.com/api/chat.postMessage", json=payload)

    async def notify_founder(self, subject: str, body: str) -> None:
        await self.send_message(
            settings.slack.founder_channel,
            text=f"*{subject}*\n{body}",
        )

    async def request_approval(
        self,
        message_id: str,
        contact_name: str,
        company_name: str,
        email_subject: str,
        email_body: str,
    ) -> None:
        """Post an approval request with approve/reject buttons."""
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f":email: *Outreach approval required*\n*To:* {contact_name} @ {company_name}",
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Subject:*\n{email_subject}"},
                ],
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"```{email_body[:500]}```"},
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Approve"},
                        "style": "primary",
                        "value": f"approve:{message_id}",
                        "action_id": "approve_message",
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Reject"},
                        "style": "danger",
                        "value": f"reject:{message_id}",
                        "action_id": "reject_message",
                    },
                ],
            },
        ]
        await self.send_message(settings.slack.approvals_channel, text="Approval needed", blocks=blocks)

    async def send_daily_brief(self, brief_text: str) -> None:
        await self.send_message(
            settings.slack.founder_channel,
            text=f":bar_chart: *Daily GTM Brief*\n\n{brief_text}",
        )

    async def close(self):
        await self._client.aclose()


# Singletons
smartlead = SmartleadClient()
linkedin = LinkedInOutreach()
slack = SlackNotifier()
