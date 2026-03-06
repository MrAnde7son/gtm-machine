"""
Daily Scheduler

Orchestrates the full GTM machine on a daily schedule:

06:00  Signal detection
07:00  Account research for top signals
08:00  Contact discovery
09:00  Message generation
10:00  Send outreach (approved messages)
12:00  Competitive intelligence scan
14:00  Response analysis batch
16:00  Content generation
17:00  Learning loop + playbook updates
18:00  Founder brief
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from typing import Any

import structlog
import schedule
import time

from orchestration.graph import outbound_graph, response_graph
from competitive_intel.monitor import CompetitorMonitor
from content_engine.engine import ContentEngine
from experiments.engine import LearningEngine
from agents.founder_briefing_agent import FounderBriefingAgent
from config.settings import settings

log = structlog.get_logger("scheduler")


class GTMMachineScheduler:
    """
    Master scheduler for the GTM Machine.
    Runs the complete autonomous revenue pipeline on a daily cadence.
    """

    def __init__(
        self,
        competitors: list[dict[str, str]] | None = None,
        signal_keywords: list[str] | None = None,
        target_domains: list[str] | None = None,
    ):
        self.competitors = competitors or [
            {"name": "CompetitorOne", "domain": "competitorone.com"},
            {"name": "CompetitorTwo", "domain": "competitortwo.com"},
        ]
        self.signal_keywords = signal_keywords or [
            "CISO", "VP Security", "security automation", "SOC2", "compliance"
        ]
        self.target_domains = target_domains or []

        self.competitor_monitor = CompetitorMonitor()
        self.competitor_monitor.set_competitors(self.competitors)

        self.content_engine = ContentEngine()
        self.learning_engine = LearningEngine()
        self.briefing_agent = FounderBriefingAgent()

        # Daily metrics accumulator
        self._daily_metrics: dict[str, Any] = self._reset_metrics()

    def _reset_metrics(self) -> dict[str, Any]:
        return {
            "date": str(date.today()),
            "emails_sent": 0,
            "replies_received": 0,
            "positive_replies": 0,
            "meetings_booked": 0,
            "pipeline_added": 0,
            "reply_rate": 0.0,
        }

    # ------------------------------------------------------------------
    # Core Pipeline Runs
    # ------------------------------------------------------------------

    async def run_outbound_pipeline(self) -> dict[str, Any]:
        """
        Full outbound pipeline: signals → research → contacts → messages → send.
        """
        log.info("outbound_pipeline_start")

        initial_state = {
            "signal_keywords": self.signal_keywords,
            "competitor_domains": [c["domain"] for c in self.competitors],
            "target_domains": self.target_domains,
            "signals": [],
            "current_signal": {},
            "account": {},
            "contacts": [],
            "primary_contact": {},
            "message_variants": [],
            "selected_message": {},
            "requires_approval": True,
            "approval_status": "pending",
            "sent_count": 0,
            "errors": [],
        }

        result = await outbound_graph.ainvoke(initial_state)

        self._daily_metrics["emails_sent"] += result.get("sent_count", 0)

        log.info(
            "outbound_pipeline_complete",
            sent=result.get("sent_count", 0),
            errors=len(result.get("errors", [])),
        )
        return result

    async def run_competitive_intelligence(self) -> list[dict[str, Any]]:
        """Scan all competitors and update battle cards."""
        log.info("competitive_scan_start")
        results = await self.competitor_monitor.run_full_scan()
        log.info("competitive_scan_complete", results=len(results))
        return results

    async def run_content_generation(self) -> list[dict[str, Any]]:
        """Generate today's content drafts."""
        log.info("content_generation_start")
        content = await self.content_engine.generate_daily_content()
        log.info("content_generation_complete", pieces=len(content))
        return content

    async def run_learning_loop(
        self, campaign_stats: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Process campaign data and update playbooks."""
        log.info("learning_loop_start")
        learnings = await self.learning_engine.run_learning_cycle(campaign_stats)
        log.info("learning_loop_complete", insights=len(learnings.get("top_insights", [])))
        return learnings

    async def run_founder_brief(
        self,
        signals: list[str],
        competitor_alerts: list[str],
        content_stats: dict[str, Any],
        pending_approvals: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Generate and send the daily founder brief."""
        return await self.briefing_agent.run({
            "date": str(date.today()),
            "metrics": self._daily_metrics,
            "top_signals": signals,
            "competitor_alerts": competitor_alerts,
            "content_stats": content_stats,
            "pending_approvals": pending_approvals,
        })

    # ------------------------------------------------------------------
    # Full Day Orchestration
    # ------------------------------------------------------------------

    async def run_full_day(self) -> dict[str, Any]:
        """
        Run the complete daily GTM machine pipeline.
        This is the main entry point called by the scheduler.
        """
        log.info("gtm_machine_daily_run_start", date=str(date.today()))
        self._daily_metrics = self._reset_metrics()

        results: dict[str, Any] = {}

        # Phase 1: Outbound (06:00–10:00)
        log.info("phase_1_outbound")
        outbound_result = await self.run_outbound_pipeline()
        results["outbound"] = outbound_result

        # Phase 2: Competitive Intel (12:00)
        log.info("phase_2_competitive")
        competitor_results = await self.run_competitive_intelligence()
        results["competitive"] = competitor_results

        # Phase 3: Content Generation (16:00)
        log.info("phase_3_content")
        content_results = await self.run_content_generation()
        results["content"] = content_results

        # Phase 4: Learning Loop (17:00)
        log.info("phase_4_learning")
        # In production: fetch real campaign stats from DB
        campaign_stats: list[dict] = []
        learning_results = await self.run_learning_loop(campaign_stats)
        results["learning"] = learning_results

        # Phase 5: Founder Brief (18:00)
        log.info("phase_5_brief")
        competitor_alerts = [
            f"{r.get('competitor_name', '')}: {len(r.get('recent_changes', []))} changes detected"
            for r in competitor_results
            if r.get("recent_changes")
        ]
        brief_result = await self.run_founder_brief(
            signals=[s.get("title", "") for s in outbound_result.get("signals", [])[:5]],
            competitor_alerts=competitor_alerts,
            content_stats={"published": len(content_results)},
            pending_approvals=[],
        )
        results["brief"] = brief_result

        log.info(
            "gtm_machine_daily_run_complete",
            emails_sent=self._daily_metrics["emails_sent"],
        )
        return results

    # ------------------------------------------------------------------
    # Scheduling Setup
    # ------------------------------------------------------------------

    def setup_schedule(self) -> None:
        """Configure the daily schedule."""
        schedule.every().day.at("06:00").do(
            lambda: asyncio.create_task(self.run_outbound_pipeline())
        )
        schedule.every().day.at("12:00").do(
            lambda: asyncio.create_task(self.run_competitive_intelligence())
        )
        schedule.every().day.at("16:00").do(
            lambda: asyncio.create_task(self.run_content_generation())
        )
        schedule.every().monday.at("18:00").do(
            lambda: asyncio.create_task(self.run_learning_loop([]))
        )

    def run_blocking(self) -> None:
        """Run the scheduler in blocking mode (production)."""
        self.setup_schedule()
        log.info("scheduler_running")
        while True:
            schedule.run_pending()
            time.sleep(60)
