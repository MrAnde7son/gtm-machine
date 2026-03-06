"""
Competitive Intelligence Monitor

Continuously tracks competitors via:
- Website scraping (positioning, features, pricing)
- Blog / PR / announcements via RSS
- Job postings (detect strategic priorities)
- G2/Capterra review monitoring
- Press release monitoring

Detects changes, generates battle cards, and triggers
displacement campaigns when appropriate.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import structlog

from tools.llm_client import llm
from tools.scraper import scraper, apify, rss
from tools.outreach import slack
from data_models.schemas import CompetitorIntelligence, CompetitorChange
from prompts.competitive_intel import (
    COMPETITOR_ANALYSIS_SYSTEM,
    COMPETITOR_WEBSITE_ANALYSIS_PROMPT,
    COMPETITOR_REVIEW_ANALYSIS_PROMPT,
    BATTLE_CARD_PROMPT,
    COUNTER_NARRATIVE_PROMPT,
)
from config.settings import settings

log = structlog.get_logger("competitive_intel")


CHANGE_DETECTION_PROMPT = """Compare old and new competitor analysis and identify what changed.

OLD ANALYSIS:
{old_analysis}

NEW ANALYSIS:
{new_analysis}

Identify changes. Focus on:
- Positioning shifts
- New features or claims
- Pricing changes
- New target markets
- Strategic pivots

Return JSON:
{{
  "changes_detected": true/false,
  "changes": [
    {{
      "type": "positioning|feature|pricing|icp|messaging",
      "description": "...",
      "severity": "low|medium|high",
      "action_items": ["..."]
    }}
  ],
  "summary": "..."
}}"""


class CompetitorMonitor:
    """
    Orchestrates competitive intelligence collection and analysis.
    """

    def __init__(self):
        self.competitors: list[dict[str, str]] = []  # [{"name": "...", "domain": "..."}]

    def set_competitors(self, competitors: list[dict[str, str]]) -> None:
        self.competitors = competitors

    async def run_full_scan(self) -> list[dict[str, Any]]:
        """Run a full competitive intelligence scan for all tracked competitors."""
        log.info("competitive_scan_start", count=len(self.competitors))

        results = []
        for competitor in self.competitors:
            try:
                intel = await self._scan_competitor(competitor)
                results.append(intel)
            except Exception as e:
                log.error("competitor_scan_failed", competitor=competitor["name"], error=str(e))

        log.info("competitive_scan_complete", results=len(results))
        return results

    async def _scan_competitor(self, competitor: dict[str, str]) -> dict[str, Any]:
        """Full scan of a single competitor."""
        name = competitor["name"]
        domain = competitor["domain"]

        log.info("scanning_competitor", name=name)

        # Parallel data collection
        website_analysis, reviews, news, jobs = await asyncio.gather(
            self._analyze_website(name, domain),
            self._analyze_reviews(name, domain),
            self._collect_news(name),
            self._collect_job_signals(name),
            return_exceptions=True,
        )

        # Detect changes vs previous analysis
        changes = await self._detect_changes(name, website_analysis)

        # Generate battle card
        battle_card = await self._generate_battle_card(
            name, website_analysis, reviews
        )

        # Generate counter-narrative
        counter_narrative = await self._generate_counter_narrative(
            name, website_analysis
        )

        intel = CompetitorIntelligence(
            competitor_name=name,
            domain=domain,
            last_scraped_at=datetime.utcnow(),
            positioning=website_analysis.get("positioning", ""),
            key_features=website_analysis.get("feature_claims", []),
            weaknesses=reviews.get("top_complaints", []) if isinstance(reviews, dict) else [],
            strengths=reviews.get("top_praises", []) if isinstance(reviews, dict) else [],
            customer_reviews_negative=[
                c.get("complaint", "") for c in
                (reviews.get("top_complaints", []) if isinstance(reviews, dict) else [])
            ],
            battle_card=battle_card,
            counter_narrative=counter_narrative,
        )

        # Add change records
        if isinstance(changes, dict) and changes.get("changes_detected"):
            for change in changes.get("changes", []):
                intel.recent_changes.append(CompetitorChange(
                    change_type=change.get("type", "unknown"),
                    description=change.get("description", ""),
                    severity=change.get("severity", "medium"),
                    action_items=change.get("action_items", []),
                ))

        # Alert founder if significant changes detected
        significant = [
            c for c in intel.recent_changes if c.severity == "high"
        ]
        if significant:
            await slack.notify_founder(
                subject=f"🚨 Competitor Alert: {name} made significant changes",
                body="\n".join(
                    f"- {c.description}" for c in significant
                ),
            )

        return intel.model_dump()

    async def _analyze_website(self, name: str, domain: str) -> dict:
        """Scrape and analyze competitor website."""
        try:
            website_text = await scraper.fetch_text(f"https://{domain}")
            pricing_text = ""
            try:
                pricing_text = await scraper.fetch_text(f"https://{domain}/pricing")
            except Exception:
                pass

            combined = f"{website_text}\n\nPricing page:\n{pricing_text}"

            result_text = await llm.acomplete(
                COMPETITOR_WEBSITE_ANALYSIS_PROMPT.format(
                    competitor_name=name,
                    website_content=combined[:4000],
                    previous_analysis="",
                ),
                system=COMPETITOR_ANALYSIS_SYSTEM,
            )
            return self._safe_parse(result_text)
        except Exception as e:
            log.warning("website_analysis_failed", competitor=name, error=str(e))
            return {}

    async def _analyze_reviews(self, name: str, domain: str) -> dict:
        """Collect and analyze G2 reviews."""
        try:
            slug = name.lower().replace(" ", "-").replace(".", "")
            reviews = await apify.scrape_g2_reviews(slug)

            if not reviews:
                return {}

            review_text = "\n".join([
                f"Rating: {r.get('rating', 'N/A')}\n"
                f"Pros: {r.get('pros', '')}\n"
                f"Cons: {r.get('cons', '')}\n"
                for r in reviews[:20]
            ])

            result_text = await llm.acomplete(
                COMPETITOR_REVIEW_ANALYSIS_PROMPT.format(
                    competitor_name=name,
                    reviews=review_text[:4000],
                ),
                system=COMPETITOR_ANALYSIS_SYSTEM,
            )
            return self._safe_parse(result_text)
        except Exception as e:
            log.warning("review_analysis_failed", competitor=name, error=str(e))
            return {}

    async def _collect_news(self, name: str) -> list[dict]:
        """Collect recent news about the competitor."""
        try:
            return await apify.scrape_news(f"{name} product announcement OR funding OR customer", 5)
        except Exception:
            return []

    async def _collect_job_signals(self, name: str) -> list[dict]:
        """Analyze job postings to infer competitor strategic direction."""
        try:
            return await apify.scrape_linkedin_jobs(name, ["engineer", "sales", "marketing"])
        except Exception:
            return []

    async def _detect_changes(self, name: str, new_analysis: dict) -> dict:
        """Compare new analysis against stored analysis to detect changes."""
        # In production: load previous analysis from DB
        # For now, return empty if no previous
        return {"changes_detected": False, "changes": []}

    async def _generate_battle_card(
        self, name: str, website_analysis: dict, reviews: dict
    ) -> str:
        """Generate a sales battle card."""
        try:
            result_text = await llm.acomplete(
                BATTLE_CARD_PROMPT.format(
                    competitor_name=name,
                    our_product_description=(
                        "We help security teams automate compliance workflows, "
                        "cutting audit prep by 70%"
                    ),
                    our_differentiators=(
                        "1. Native integrations vs manual CSV imports\n"
                        "2. AI-powered evidence collection\n"
                        "3. Real-time control monitoring"
                    ),
                    competitor_analysis=str(website_analysis)[:2000],
                    common_objections=[
                        "We already use another tool",
                        "Too expensive",
                        "We don't have the headcount to implement",
                    ],
                    win_stories=[],
                ),
                system=COMPETITOR_ANALYSIS_SYSTEM,
            )
            data = self._safe_parse(result_text)
            import json
            return json.dumps(data.get("battle_card", {}), indent=2)
        except Exception:
            return ""

    async def _generate_counter_narrative(
        self, name: str, website_analysis: dict
    ) -> str:
        """Generate a counter-narrative to use in content and outreach."""
        try:
            result_text = await llm.acomplete(
                COUNTER_NARRATIVE_PROMPT.format(
                    competitor_name=name,
                    their_narrative=website_analysis.get("positioning", ""),
                    weak_points="\n".join(website_analysis.get("weakness_signals", [])),
                    market_shift="Security teams are moving from checkbox compliance to continuous monitoring",
                    our_strengths="Real-time, automated, integrated",
                ),
                system=COMPETITOR_ANALYSIS_SYSTEM,
            )
            data = self._safe_parse(result_text)
            return data.get("counter_narrative", "")
        except Exception:
            return ""

    def _safe_parse(self, text: str) -> dict:
        import json, re
        clean = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
        start = clean.find("{")
        if start > 0:
            clean = clean[start:]
        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            return {}
