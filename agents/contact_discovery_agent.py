"""
Contact Discovery Agent

For a researched account, finds the right contacts to reach out to:
- Queries Apollo.io / Hunter.io for contacts matching ICP titles
- Verifies email addresses
- Enriches with LinkedIn data
- Assigns buying roles (champion, decision maker, influencer)
- Builds contact personas for personalization
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from agents.base_agent import BaseAgent
from data_models.schemas import Contact, ContactEnrichment
from tools.crm import crm
from config.settings import settings


PERSONA_GENERATION_PROMPT = """Build a contact persona for personalized outreach.

CONTACT:
- Name: {first_name} {last_name}
- Title: {title}
- Company: {company_name}
- Industry: {industry}
- LinkedIn bio: {bio}
- Recent LinkedIn posts: {recent_posts}
- Company pain points: {company_pain_points}

Generate:
1. A persona label (e.g. "Security-Obsessed CTO", "Compliance-Driven VP Eng")
2. A 2-paragraph persona summary describing their likely:
   - Day-to-day challenges
   - Priorities and KPIs they care about
   - Communication style preferences
   - What would make them open an email vs ignore it
3. Their buying role at this company

Return JSON:
{{
  "persona_label": "...",
  "persona_summary": "...",
  "buying_role": "champion|decision_maker|influencer|blocker|end_user",
  "key_motivations": ["..."],
  "communication_preferences": "...",
  "likely_objections": ["..."]
}}"""


class ApolloClient:
    """Apollo.io API client for contact discovery and enrichment."""

    BASE_URL = "https://api.apollo.io/v1"

    def __init__(self):
        self.api_key = settings.metadata.get("apollo_api_key", "") if hasattr(settings, "metadata") else ""
        import os
        self.api_key = os.getenv("APOLLO_API_KEY", "")
        self._client = httpx.AsyncClient(timeout=30)

    async def search_contacts(
        self,
        domain: str,
        titles: list[str],
        seniority: list[str] | None = None,
    ) -> list[dict]:
        """Search for contacts at a domain matching title/seniority filters."""
        try:
            resp = await self._client.post(
                f"{self.BASE_URL}/mixed_people/search",
                headers={"Content-Type": "application/json", "Cache-Control": "no-cache"},
                json={
                    "api_key": self.api_key,
                    "q_organization_domains": domain,
                    "page": 1,
                    "per_page": 10,
                    "person_titles": titles,
                    "person_seniority": seniority or ["director", "vp", "c_suite", "founder"],
                },
            )
            resp.raise_for_status()
            return resp.json().get("people", [])
        except Exception:
            return []

    async def enrich_contact(self, email: str) -> dict:
        """Enrich a contact by email address."""
        try:
            resp = await self._client.post(
                f"{self.BASE_URL}/people/match",
                json={"api_key": self.api_key, "email": email},
            )
            resp.raise_for_status()
            return resp.json().get("person", {})
        except Exception:
            return {}

    async def close(self):
        await self._client.aclose()


class ContactDiscoveryAgent(BaseAgent):
    """
    Discovers and enriches contacts for a given account.
    Prioritizes contacts by buying role relevance and persona fit.
    """

    name = "contact_discovery_agent"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.apollo = ApolloClient()

    async def run(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """
        Input: { account: Account dict, target_titles: [], max_contacts: int }
        Output: { contacts: [Contact dicts], primary_contact_id }
        """
        account = input_data["account"]
        target_titles = input_data.get("target_titles", settings.icp_titles)
        max_contacts = input_data.get("max_contacts", 3)

        self.log.info("contact_discovery_start", domain=account["domain"])

        # Discover contacts via Apollo
        raw_contacts = await self.apollo.search_contacts(
            domain=account["domain"],
            titles=target_titles,
        )

        contacts: list[Contact] = []
        for raw in raw_contacts[:max_contacts]:
            contact = await self._build_contact(raw, account)
            if contact and not contact.do_not_contact:
                contacts.append(contact)

        # Score and rank contacts
        contacts = self._rank_contacts(contacts)

        # Sync to CRM
        for contact in contacts:
            try:
                hs_id = await crm.upsert_contact(contact, account.get("crm_id", ""))
                contact.crm_id = hs_id
            except Exception as e:
                self.log.warning("contact_crm_sync_failed", error=str(e))

        primary = contacts[0] if contacts else None

        self.log.info(
            "contact_discovery_complete",
            domain=account["domain"],
            contacts_found=len(contacts),
        )

        return {
            "contacts": [c.model_dump() for c in contacts],
            "primary_contact_id": primary.id if primary else None,
        }

    async def _build_contact(
        self, raw: dict, account: dict
    ) -> Contact | None:
        """Build a Contact model from Apollo raw data + LinkedIn enrichment."""
        email = raw.get("email") or raw.get("personal_emails", [None])[0]

        contact = Contact(
            account_id=account["id"],
            first_name=raw.get("first_name", ""),
            last_name=raw.get("last_name", ""),
            email=email,
            email_verified=raw.get("email_status") == "verified",
            title=raw.get("title", ""),
            seniority=raw.get("seniority", ""),
            department=raw.get("departments", [""])[0] if raw.get("departments") else "",
            linkedin_url=raw.get("linkedin_url", ""),
            location=raw.get("city", ""),
            enrichment=ContactEnrichment(source="apollo", confidence=0.8),
        )

        # Generate persona
        try:
            persona_text = await self.llm.acomplete(
                PERSONA_GENERATION_PROMPT.format(
                    first_name=contact.first_name,
                    last_name=contact.last_name,
                    title=contact.title,
                    company_name=account["name"],
                    industry=account.get("industry", ""),
                    bio=raw.get("headline", ""),
                    recent_posts="",
                    company_pain_points="\n".join(account.get("pain_points", [])),
                ),
                system="You are an expert in B2B buyer psychology.",
                model=settings.anthropic.fast_model,
            )
            persona_data = self._safe_json_parse(persona_text)
            contact.persona_label = persona_data.get("persona_label", "")
            contact.persona_summary = persona_data.get("persona_summary", "")
            contact.buying_role = persona_data.get("buying_role", "influencer")
        except Exception as e:
            self.log.warning("persona_generation_failed", error=str(e))

        # Store persona in vector memory
        await self.memory.store(
            entity_type="contact_persona",
            entity_id=contact.id,
            content=f"{contact.title} at {account['name']}: {contact.persona_summary}",
            metadata={"buying_role": contact.buying_role, "title": contact.title},
        )

        return contact

    def _rank_contacts(self, contacts: list[Contact]) -> list[Contact]:
        """Rank contacts by buying role priority."""
        role_priority = {
            "decision_maker": 5,
            "champion": 4,
            "influencer": 3,
            "end_user": 2,
            "blocker": 1,
        }
        return sorted(
            contacts,
            key=lambda c: role_priority.get(c.buying_role or "influencer", 0),
            reverse=True,
        )
