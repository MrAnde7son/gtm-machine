"""
Inbound Content Engine

Produces a steady stream of founder-voice content:
- Daily LinkedIn posts (thought leadership, hot takes, research)
- Twitter threads
- Blog articles
- Newsletter issues

Pipeline:
1. Trend detection (news, discussions, hashtag monitoring)
2. Content ideation (AI generates 5 angles)
3. Draft generation (founder voice)
4. Approval gate (Slack notification to founder)
5. Scheduling (Buffer/LinkedIn API)
6. Performance tracking
7. Learning loop (what works → more of it)
"""

from __future__ import annotations

import asyncio
from datetime import datetime, date, timedelta
from typing import Any

import structlog

from tools.llm_client import llm
from tools.scraper import apify, rss
from tools.outreach import slack
from data_models.schemas import Content, ContentType, ContentPerformance
from prompts.content_creation import (
    CONTENT_SYSTEM,
    LINKEDIN_POST_PROMPT,
    THOUGHT_LEADERSHIP_PROMPT,
    TREND_ANALYSIS_PROMPT,
    CONTENT_PERFORMANCE_ANALYSIS_PROMPT,
)

log = structlog.get_logger("content_engine")

# RSS feeds to monitor for trending topics
INDUSTRY_RSS_FEEDS = [
    "https://feeds.feedburner.com/TheHackersNews",
    "https://www.darkreading.com/rss_simple.asp",
    "https://feeds.feedburner.com/securityweek",
    "https://krebsonsecurity.com/feed/",
]


class ContentEngine:
    """
    Autonomously generates and schedules founder content.
    """

    def __init__(self):
        self.content_calendar: list[dict[str, Any]] = []

    async def generate_daily_content(self) -> list[dict[str, Any]]:
        """Generate today's content plan: 1 LinkedIn post + optionally 1 long-form piece."""
        log.info("content_generation_start", date=str(date.today()))

        # 1. Collect trending topics
        trends = await self._collect_trends()

        # 2. Identify best content opportunities
        opportunities = await self._identify_opportunities(trends)

        # 3. Generate content for top 2 opportunities
        generated: list[Content] = []
        for opportunity in opportunities[:2]:
            try:
                content = await self._generate_content(opportunity)
                if content:
                    generated.append(content)
            except Exception as e:
                log.error("content_generation_failed", topic=opportunity.get("topic"), error=str(e))

        # 4. Send to founder for approval
        for content in generated:
            await self._request_approval(content)

        log.info("content_generation_complete", generated=len(generated))
        return [c.model_dump() for c in generated]

    async def _collect_trends(self) -> list[dict[str, Any]]:
        """Gather trending topics from multiple sources."""
        headlines = []

        # RSS feeds
        rss_tasks = [rss.fetch_feed(feed) for feed in INDUSTRY_RSS_FEEDS]
        feed_results = await asyncio.gather(*rss_tasks, return_exceptions=True)

        for result in feed_results:
            if isinstance(result, list):
                headlines.extend([item.get("title", "") for item in result[:5]])

        # News search
        try:
            security_news = await apify.scrape_news(
                "cybersecurity OR compliance OR security automation",
                max_results=10,
            )
            headlines.extend([a.get("title", "") for a in security_news])
        except Exception:
            pass

        return [{"headline": h} for h in headlines[:30]]

    async def _identify_opportunities(
        self, trends: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Use LLM to identify the best content opportunities from trends."""
        if not trends:
            return self._default_content_calendar()

        headlines_text = "\n".join(
            f"- {t.get('headline', '')}" for t in trends[:20]
        )

        result_text = await llm.acomplete(
            TREND_ANALYSIS_PROMPT.format(
                headlines=headlines_text,
                trending_topics="security automation, AI in security, compliance burden",
                audience="CISOs, VPs of Security, Security Engineers at B2B SaaS companies",
                product_category="security compliance automation",
                recent_posts=self._get_recent_posts_summary(),
            ),
            system=CONTENT_SYSTEM,
        )

        result = self._safe_parse(result_text)
        return result.get("opportunities", self._default_content_calendar())

    async def _generate_content(self, opportunity: dict[str, Any]) -> Content | None:
        """Generate a single piece of content."""
        post_type = opportunity.get("post_type", "hot_take")
        topic = opportunity.get("topic", "")
        urgency = opportunity.get("urgency", "this_week")

        if urgency == "today":
            content_type = ContentType.LINKEDIN_POST
        else:
            content_type = ContentType.LINKEDIN_POST  # Default for now

        if content_type == ContentType.LINKEDIN_POST:
            result_text = await llm.acomplete(
                LINKEDIN_POST_PROMPT.format(
                    topic=topic,
                    trend_or_hook=opportunity.get("why_relevant_now", ""),
                    audience="CISOs and VP Security at B2B SaaS companies",
                    key_insight=opportunity.get("angle", ""),
                    data_points="",
                    post_type=post_type,
                ),
                system=CONTENT_SYSTEM,
                temperature=0.7,  # More creative for content
            )
            result = self._safe_parse(result_text)

            return Content(
                type=content_type,
                body=result.get("post", ""),
                hook=result.get("hook", ""),
                topic=topic,
                platform="linkedin",
                keywords=result.get("hashtags", []),
                trend_source=opportunity.get("why_relevant_now", ""),
                generated_by_agent="content_engine",
                metadata={
                    "post_type": post_type,
                    "estimated_engagement": result.get("estimated_engagement", "medium"),
                    "word_count": result.get("word_count", 0),
                },
            )

        return None

    async def _request_approval(self, content: Content) -> None:
        """Send content to founder for review via Slack."""
        preview = content.body[:300] + ("..." if len(content.body) > 300 else "")
        await slack.notify_founder(
            subject=f"📝 Content ready for review: {content.topic}",
            body=(
                f"*Type:* {content.type.value}\n"
                f"*Platform:* {content.platform}\n"
                f"*Estimated engagement:* {content.metadata.get('estimated_engagement', 'unknown')}\n\n"
                f"*Preview:*\n```{preview}```\n\n"
                f"Reply `:white_check_mark:` to approve or `:x:` to reject."
            ),
        )

    async def analyze_performance(
        self, posts_with_metrics: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Analyze content performance to improve future content."""
        if not posts_with_metrics:
            return {}

        posts_text = "\n\n".join([
            f"Post: {p.get('body', '')[:200]}\n"
            f"Engagement: {p.get('performance', {})}"
            for p in posts_with_metrics[:20]
        ])

        result_text = await llm.acomplete(
            CONTENT_PERFORMANCE_ANALYSIS_PROMPT.format(
                posts_with_metrics=posts_text,
            ),
            system=CONTENT_SYSTEM,
        )
        return self._safe_parse(result_text)

    def _get_recent_posts_summary(self) -> str:
        """Return a summary of recent posts to avoid repetition."""
        # In production: query DB for last 10 published posts
        return "1. AI in security is not replacing teams\n2. Why compliance checklists fail"

    def _default_content_calendar(self) -> list[dict[str, Any]]:
        """Fallback content calendar when no trends detected."""
        return [
            {
                "topic": "Why security teams need automation, not more headcount",
                "angle": "Counterintuitive take: adding engineers doesn't scale compliance",
                "post_type": "hot_take",
                "urgency": "today",
                "potential_reach": "high",
                "why_relevant_now": "Hiring freezes in tech",
            },
            {
                "topic": "The hidden cost of manual compliance evidence collection",
                "angle": "Most teams spend 40% of audit prep on screenshots. Here's what that costs.",
                "post_type": "research_finding",
                "urgency": "this_week",
                "potential_reach": "medium",
                "why_relevant_now": "SOC2 season",
            },
        ]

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
