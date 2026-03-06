"""
HubSpot CRM integration for syncing accounts, contacts,
deals, and activities.
"""

from __future__ import annotations

import structlog
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings
from data_models.schemas import Account, Contact, Message

log = structlog.get_logger()


class HubSpotCRM:
    """
    Thin async wrapper around the HubSpot v3 API.
    Handles contacts, companies, deals, and engagement logging.
    """

    BASE_URL = "https://api.hubapi.com"

    def __init__(self):
        self.api_key = settings.hubspot.api_key
        self._client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=30,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def _get(self, path: str, params: dict | None = None) -> dict[str, Any]:
        resp = await self._client.get(path, params=params)
        resp.raise_for_status()
        return resp.json()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def _post(self, path: str, data: dict) -> dict[str, Any]:
        resp = await self._client.post(path, json=data)
        resp.raise_for_status()
        return resp.json()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def _patch(self, path: str, data: dict) -> dict[str, Any]:
        resp = await self._client.patch(path, json=data)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Companies (Accounts)
    # ------------------------------------------------------------------

    async def upsert_company(self, account: Account) -> str:
        """Create or update a company in HubSpot. Returns HubSpot ID."""
        props = {
            "name": account.name,
            "domain": account.domain,
            "industry": account.industry or "",
            "numberofemployees": str(account.employee_count or ""),
            "country": account.country or "",
            "description": account.research_summary or "",
        }

        # Try to find existing
        search_resp = await self._post(
            "/crm/v3/objects/companies/search",
            {
                "filterGroups": [{
                    "filters": [{
                        "propertyName": "domain",
                        "operator": "EQ",
                        "value": account.domain,
                    }]
                }]
            },
        )

        if search_resp.get("total", 0) > 0:
            hs_id = search_resp["results"][0]["id"]
            await self._patch(f"/crm/v3/objects/companies/{hs_id}", {"properties": props})
            log.info("crm_company_updated", hs_id=hs_id, domain=account.domain)
        else:
            result = await self._post("/crm/v3/objects/companies", {"properties": props})
            hs_id = result["id"]
            log.info("crm_company_created", hs_id=hs_id, domain=account.domain)

        return hs_id

    # ------------------------------------------------------------------
    # Contacts
    # ------------------------------------------------------------------

    async def upsert_contact(self, contact: Contact, hs_company_id: str) -> str:
        """Create or update a contact and associate with company."""
        props = {
            "firstname": contact.first_name,
            "lastname": contact.last_name,
            "email": contact.email or "",
            "jobtitle": contact.title or "",
            "linkedinbio": contact.linkedin_url or "",
        }

        search_resp = await self._post(
            "/crm/v3/objects/contacts/search",
            {
                "filterGroups": [{
                    "filters": [{
                        "propertyName": "email",
                        "operator": "EQ",
                        "value": contact.email or f"{contact.first_name}.{contact.last_name}@placeholder",
                    }]
                }]
            },
        )

        if search_resp.get("total", 0) > 0:
            hs_id = search_resp["results"][0]["id"]
            await self._patch(f"/crm/v3/objects/contacts/{hs_id}", {"properties": props})
        else:
            result = await self._post("/crm/v3/objects/contacts", {"properties": props})
            hs_id = result["id"]

        # Associate with company
        await self._post(
            f"/crm/v3/objects/contacts/{hs_id}/associations/companies/{hs_company_id}/contact_to_company",
            {},
        )

        log.info("crm_contact_upserted", hs_id=hs_id, email=contact.email)
        return hs_id

    # ------------------------------------------------------------------
    # Engagements (email activity)
    # ------------------------------------------------------------------

    async def log_email_sent(self, message: Message, hs_contact_id: str) -> None:
        """Log an outbound email as an engagement in HubSpot."""
        await self._post(
            "/engagements/v1/engagements",
            {
                "engagement": {
                    "active": True,
                    "type": "EMAIL",
                    "timestamp": int(message.sent_at.timestamp() * 1000) if message.sent_at else None,
                },
                "associations": {
                    "contactIds": [int(hs_contact_id)],
                },
                "metadata": {
                    "from": {"email": "founder@company.io"},
                    "to": [{"email": message.metadata.get("to_email", "")}],
                    "subject": message.subject or "",
                    "html": message.body,
                },
            },
        )
        log.info("crm_email_logged", contact_id=hs_contact_id)

    async def create_deal(
        self,
        account_hs_id: str,
        contact_hs_id: str,
        deal_name: str,
        stage: str = "appointmentscheduled",
    ) -> str:
        """Create a deal when a meeting is booked."""
        result = await self._post(
            "/crm/v3/objects/deals",
            {
                "properties": {
                    "dealname": deal_name,
                    "dealstage": stage,
                    "pipeline": "default",
                }
            },
        )
        deal_id = result["id"]

        # Associate
        for obj_type, obj_id in [("companies", account_hs_id), ("contacts", contact_hs_id)]:
            await self._post(
                f"/crm/v3/objects/deals/{deal_id}/associations/{obj_type}/{obj_id}/deal_to_{obj_type[:-1]}",
                {},
            )

        log.info("crm_deal_created", deal_id=deal_id, deal_name=deal_name)
        return deal_id

    async def close(self):
        await self._client.aclose()


# Singleton
crm = HubSpotCRM()
