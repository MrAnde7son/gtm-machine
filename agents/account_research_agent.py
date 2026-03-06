"""
Account Research Agent

Given a company domain or name, performs deep research to:
- Scrape website, pricing, about, blog
- Collect news and job postings
- Identify tech stack via BuiltWith/job descriptions
- Score ICP fit
- Generate research summary for message personalization
- Store account in CRM and vector memory
"""

from __future__ import annotations

import asyncio
from typing import Any

from agents.base_agent import BaseAgent
from data_models.schemas import Account, TechStack, AccountFunding
from tools.scraper import scraper, apify
from tools.crm import crm
from config.settings import settings
from prompts.account_research import (
    ACCOUNT_RESEARCH_SYSTEM,
    ACCOUNT_RESEARCH_PROMPT,
    ICP_SCORE_PROMPT,
)


class AccountResearchAgent(BaseAgent):
    """
    Performs comprehensive account research before any outreach.
    Produces a rich account profile for downstream personalization.
    """

    name = "account_research_agent"

    async def run(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """
        Input: { domain, company_name (optional), signals [] }
        Output: { account: Account, icp_score, research_summary }
        """
        domain = input_data["domain"]
        company_name = input_data.get("company_name", domain)
        signals = input_data.get("signals", [])

        self.log.info("account_research_start", domain=domain)

        # Parallel data collection
        website_text, news, jobs, linkedin_data = await asyncio.gather(
            self._scrape_website(domain),
            self._get_news(company_name),
            self._get_job_postings(company_name),
            self._get_linkedin_data(company_name),
            return_exceptions=True,
        )

        # Build research context
        research_prompt = ACCOUNT_RESEARCH_PROMPT.format(
            company_name=company_name,
            domain=domain,
            industry=input_data.get("industry", "Unknown"),
            employee_count=input_data.get("employee_count", "Unknown"),
            signals="\n".join([s.get("description", "") for s in signals]),
            website_text=(website_text or "")[:3000],
            recent_news=self._format_news(news),
            job_postings=self._format_jobs(jobs),
            linkedin_about=(linkedin_data or {}).get("description", ""),
        )

        result_text = await self.llm.acomplete(
            research_prompt,
            system=ACCOUNT_RESEARCH_SYSTEM,
        )
        research = self._safe_json_parse(result_text)

        # Score ICP fit
        icp_score_text = await self.llm.acomplete(
            ICP_SCORE_PROMPT.format(
                target_industries=settings.icp_industries,
                target_sizes=settings.icp_employee_ranges,
                target_geos=settings.icp_geographies,
                tech_signals=["security tools", "compliance platforms"],
                buying_triggers=["new CISO", "funding round", "compliance requirement"],
                company_profile=research.get("research_summary", ""),
            ),
            system="You are an ICP scoring expert. Be objective and evidence-based.",
            model=settings.anthropic.fast_model,
        )
        icp_data = self._safe_json_parse(icp_score_text)

        # Construct Account object
        account = Account(
            name=company_name,
            domain=domain,
            industry=input_data.get("industry"),
            employee_count=input_data.get("employee_count"),
            icp_score=research.get("icp_score") or icp_data.get("score", 0.5),
            pain_points=research.get("pain_points", []),
            recent_news=self._format_news(news, as_list=True),
            job_postings=self._format_jobs(jobs, as_list=True),
            competitors_used=research.get("competitors_used", []),
            research_summary=research.get("research_summary", ""),
            value_proposition=research.get("value_proposition", ""),
            tags=icp_data.get("fit_factors", []) + [icp_data.get("tier", "")],
        )

        # Parse tech stack
        for ts_item in research.get("tech_stack", []):
            if isinstance(ts_item, dict):
                account.tech_stack.append(TechStack(
                    category=ts_item.get("category", ""),
                    tools=ts_item.get("tools", []),
                ))

        # Sync to CRM
        try:
            hs_id = await crm.upsert_company(account)
            account.crm_id = hs_id
        except Exception as e:
            self.log.warning("crm_sync_failed", error=str(e))

        # Store in vector memory for future retrieval
        await self.memory.store(
            entity_type="account",
            entity_id=account.id,
            content=f"{company_name}: {account.research_summary}",
            metadata={"domain": domain, "icp_score": account.icp_score},
        )

        self.log.info(
            "account_research_complete",
            domain=domain,
            icp_score=account.icp_score,
            tier=icp_data.get("tier"),
        )

        return {
            "account": account.model_dump(),
            "icp_data": icp_data,
            "outreach_angle": research.get("outreach_angle", ""),
        }

    async def _scrape_website(self, domain: str) -> str:
        """Scrape the company homepage and about page."""
        try:
            texts = await asyncio.gather(
                scraper.fetch_text(f"https://{domain}"),
                scraper.fetch_text(f"https://{domain}/about"),
                return_exceptions=True,
            )
            combined = " ".join(
                t for t in texts if isinstance(t, str)
            )
            return combined[:4000]
        except Exception as e:
            self.log.warning("website_scrape_failed", domain=domain, error=str(e))
            return ""

    async def _get_news(self, company_name: str) -> list[dict]:
        """Fetch recent news articles."""
        try:
            return await apify.scrape_news(company_name, max_results=5)
        except Exception:
            return []

    async def _get_job_postings(self, company_name: str) -> list[dict]:
        """Fetch recent job postings."""
        try:
            return await apify.scrape_linkedin_jobs(company_name, ["security", "engineering"])
        except Exception:
            return []

    async def _get_linkedin_data(self, company_name: str) -> dict:
        """Fetch LinkedIn company data."""
        try:
            results = await apify.scrape_linkedin_company(
                f"https://www.linkedin.com/company/{company_name.lower().replace(' ', '-')}"
            )
            return results
        except Exception:
            return {}

    def _format_news(self, news: Any, as_list: bool = False) -> Any:
        if isinstance(news, Exception) or not news:
            return [] if as_list else ""
        if as_list:
            return [f"{a.get('title', '')} - {a.get('summary', '')[:100]}" for a in news[:5]]
        return "\n".join(
            f"- {a.get('title', '')} ({a.get('published', '')})"
            for a in news[:5]
        )

    def _format_jobs(self, jobs: Any, as_list: bool = False) -> Any:
        if isinstance(jobs, Exception) or not jobs:
            return [] if as_list else ""
        if as_list:
            return [j.get("title", "") for j in jobs[:10]]
        return "\n".join(f"- {j.get('title', '')}" for j in jobs[:10])
