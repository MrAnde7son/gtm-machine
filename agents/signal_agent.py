"""
Market Signal Agent

Continuously monitors multiple data sources to detect buying signals:
- Job postings (hiring security, compliance, or relevant roles)
- Funding rounds (new budget to spend)
- Leadership changes (new decision-maker = new opportunity)
- Product launches (new use case emerging)
- Technology stack changes (migrating off a competitor)
- News mentions (company growing, expanding, rebranding)
- G2 reviews mentioning competitors (churning signals)
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

from agents.base_agent import BaseAgent
from data_models.schemas import Signal, SignalType, SignalStrength
from tools.scraper import apify, rss, scraper
from tools.llm_client import llm
from config.settings import settings


SIGNAL_DETECTION_PROMPT = """You are a buying-signal detector for a B2B SaaS company.
Analyze this content and determine if it contains a buying signal for our product.

OUR PRODUCT CATEGORY: {product_category}
OUR TARGET ICP: {icp_description}

CONTENT TO ANALYZE:
Source: {source}
Content: {content}

Determine:
1. Is there a buying signal present?
2. What type of signal?
3. How strong is the signal?
4. Which company is involved (if detectable)?
5. What action should be taken?

Return JSON:
{{
  "has_signal": true/false,
  "signal_type": "job_posting|funding_round|leadership_change|product_launch|tech_stack_change|competitor_churn|linkedin_activity|news_mention|g2_review",
  "strength": "low|medium|high|critical",
  "company_name": "...",
  "company_domain": "...",
  "title": "One-line signal description",
  "description": "2-3 sentence explanation of why this is a signal",
  "urgency_score": 0.0-1.0,
  "relevance_score": 0.0-1.0,
  "recommended_action": "research_account|add_to_campaign|flag_for_review|ignore"
}}"""


COMPETITOR_CHURN_SIGNAL_PROMPT = """Analyze this G2 review for competitor displacement signals.

COMPETITOR: {competitor_name}
REVIEW RATING: {rating}
REVIEW TEXT: {review_text}

Is this reviewer a potential target for displacement? Extract:
- Pain points expressed
- Likelihood they're evaluating alternatives
- Their company type (if detectable)
- Urgency of their frustration

Return JSON:
{{
  "is_displacement_candidate": true/false,
  "pain_points": ["..."],
  "urgency": "low|medium|high",
  "company_signals": "...",
  "displacement_angle": "..."
}}"""


class SignalAgent(BaseAgent):
    """
    Detects and scores buying signals from multiple data sources.
    Runs continuously, feeding qualified signals to the Lead Intelligence Engine.
    """

    name = "signal_agent"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.product_category = "security automation"  # Override per deployment
        self.icp_description = (
            f"Companies in {settings.icp_industries} "
            f"with {settings.icp_employee_ranges} employees "
            f"looking for {self.product_category}"
        )

    async def run(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """Run all signal detection sources in parallel."""
        self.log.info("signal_agent_start")

        tasks = [
            self._detect_job_posting_signals(input_data.get("keywords", [])),
            self._detect_news_signals(input_data.get("company_domains", [])),
            self._detect_competitor_churn_signals(input_data.get("competitors", [])),
            self._detect_linkedin_signals(input_data.get("target_accounts", [])),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        signals: list[Signal] = []
        for result in results:
            if isinstance(result, Exception):
                self.log.error("signal_source_failed", error=str(result))
            elif isinstance(result, list):
                signals.extend(result)

        # Score and filter
        qualified = [s for s in signals if s.relevance_score >= 0.6]
        qualified.sort(key=lambda s: s.urgency_score + s.relevance_score, reverse=True)

        self.log.info(
            "signal_detection_complete",
            total_detected=len(signals),
            qualified=len(qualified),
        )

        return {
            "signals": [s.model_dump() for s in qualified],
            "total_detected": len(signals),
            "qualified_count": len(qualified),
        }

    async def _detect_job_posting_signals(self, keywords: list[str]) -> list[Signal]:
        """Detect companies hiring for roles that indicate buying intent."""
        if not keywords:
            keywords = ["CISO", "security engineer", "SOC analyst", "compliance manager"]

        signals: list[Signal] = []

        try:
            jobs = await apify.scrape_linkedin_jobs("", keywords)
            for job in jobs:
                content = f"""
                Job Title: {job.get('title', '')}
                Company: {job.get('company', '')}
                Description: {job.get('description', '')[:500]}
                """

                analysis = await self._analyze_signal(content, "linkedin_job_posting")
                if analysis.get("has_signal"):
                    signal = Signal(
                        signal_type=SignalType.JOB_POSTING,
                        strength=SignalStrength(analysis.get("strength", "medium")),
                        title=analysis.get("title", job.get("title", "")),
                        description=analysis.get("description", ""),
                        source_url=job.get("url", ""),
                        source_name="LinkedIn Jobs",
                        raw_data=job,
                        relevance_score=analysis.get("relevance_score", 0.5),
                        urgency_score=analysis.get("urgency_score", 0.5),
                        metadata={
                            "company_name": analysis.get("company_name", ""),
                            "company_domain": analysis.get("company_domain", ""),
                        },
                    )
                    signals.append(signal)
        except Exception as e:
            self.log.error("job_signal_detection_failed", error=str(e))

        return signals

    async def _detect_news_signals(self, domains: list[str]) -> list[Signal]:
        """Detect funding rounds, leadership changes, product launches via news."""
        signals: list[Signal] = []

        queries = [
            f"{domain} funding round OR series" for domain in domains[:10]
        ] + [
            "B2B SaaS series B funding 2024",
            "new CISO appointed",
            "security breach compliance fine",
        ]

        for query in queries[:5]:  # Rate limit
            try:
                articles = await apify.scrape_news(query, max_results=5)
                for article in articles:
                    content = f"{article.get('title', '')} {article.get('description', '')}"
                    analysis = await self._analyze_signal(content, "news_article")

                    if analysis.get("has_signal") and analysis.get("relevance_score", 0) >= 0.6:
                        signal_type = self._map_signal_type(analysis.get("signal_type", ""))
                        signal = Signal(
                            signal_type=signal_type,
                            strength=SignalStrength(analysis.get("strength", "medium")),
                            title=analysis.get("title", article.get("title", "")),
                            description=analysis.get("description", ""),
                            source_url=article.get("url", ""),
                            source_name=article.get("source", "News"),
                            raw_data=article,
                            relevance_score=analysis.get("relevance_score", 0.5),
                            urgency_score=analysis.get("urgency_score", 0.5),
                            metadata={
                                "company_name": analysis.get("company_name", ""),
                                "company_domain": analysis.get("company_domain", ""),
                            },
                        )
                        signals.append(signal)
            except Exception as e:
                self.log.error("news_signal_failed", query=query, error=str(e))

        return signals

    async def _detect_competitor_churn_signals(self, competitors: list[str]) -> list[Signal]:
        """Monitor G2/Capterra for negative reviews indicating churning customers."""
        signals: list[Signal] = []

        for competitor in competitors:
            try:
                reviews = await apify.scrape_g2_reviews(competitor.lower().replace(" ", "-"))

                for review in reviews:
                    if review.get("rating") and float(review.get("rating", "5")) <= 3:
                        prompt = COMPETITOR_CHURN_SIGNAL_PROMPT.format(
                            competitor_name=competitor,
                            rating=review.get("rating", ""),
                            review_text=f"{review.get('pros', '')} {review.get('cons', '')}",
                        )
                        result_text = await self.llm.acomplete(
                            prompt,
                            system="You are a competitive intelligence analyst.",
                            model=settings.anthropic.fast_model,
                        )
                        result = self._safe_json_parse(result_text)

                        if result.get("is_displacement_candidate"):
                            signals.append(Signal(
                                signal_type=SignalType.COMPETITOR_CHURN,
                                strength=SignalStrength.HIGH if result.get("urgency") == "high" else SignalStrength.MEDIUM,
                                title=f"Unhappy {competitor} customer - displacement opportunity",
                                description=result.get("displacement_angle", ""),
                                source_name=f"G2 - {competitor}",
                                raw_data=review,
                                relevance_score=0.8,
                                urgency_score=0.9 if result.get("urgency") == "high" else 0.6,
                            ))
            except Exception as e:
                self.log.error("competitor_churn_detection_failed", competitor=competitor, error=str(e))

        return signals

    async def _detect_linkedin_signals(self, target_accounts: list[dict]) -> list[Signal]:
        """Monitor LinkedIn activity of target accounts and contacts."""
        signals: list[Signal] = []
        # Placeholder: In production, use LinkedIn API or PhantomBuster
        # to monitor post activity, job changes, etc.
        return signals

    async def _analyze_signal(self, content: str, source: str) -> dict:
        """Use LLM to determine if content contains a buying signal."""
        prompt = SIGNAL_DETECTION_PROMPT.format(
            product_category=self.product_category,
            icp_description=self.icp_description,
            source=source,
            content=content[:1000],
        )
        result_text = await self.llm.acomplete(
            prompt,
            system="You are a B2B buying signal detector. Be conservative - only flag genuine signals.",
            model=settings.anthropic.fast_model,
            max_tokens=512,
        )
        return self._safe_json_parse(result_text)

    def _map_signal_type(self, raw_type: str) -> SignalType:
        mapping = {
            "job_posting": SignalType.JOB_POSTING,
            "funding_round": SignalType.FUNDING_ROUND,
            "leadership_change": SignalType.LEADERSHIP_CHANGE,
            "product_launch": SignalType.PRODUCT_LAUNCH,
            "tech_stack_change": SignalType.TECH_STACK_CHANGE,
            "competitor_churn": SignalType.COMPETITOR_CHURN,
            "news_mention": SignalType.NEWS_MENTION,
            "g2_review": SignalType.G2_REVIEW,
        }
        return mapping.get(raw_type, SignalType.NEWS_MENTION)
