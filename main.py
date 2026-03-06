"""
GTM Machine - Main Entry Point

Usage:
    # Run full daily pipeline once
    python main.py run-once

    # Start continuous scheduler (production)
    python main.py serve

    # Run outbound pipeline only
    python main.py outbound

    # Run competitive intelligence scan
    python main.py competitive

    # Generate content
    python main.py content

    # Analyze responses (pass reply data via stdin)
    python main.py analyze-response
"""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

import structlog

from orchestration.scheduler import GTMMachineScheduler
from config.settings import settings

log = structlog.get_logger("main")

# ---------------------------------------------------------------------------
# Configure structured logging
# ---------------------------------------------------------------------------

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="ISO"),
        structlog.dev.ConsoleRenderer() if settings.env == "development"
        else structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        getattr(__import__("logging"), settings.log_level)
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)


# ---------------------------------------------------------------------------
# CLI Commands
# ---------------------------------------------------------------------------

async def cmd_run_once(scheduler: GTMMachineScheduler) -> None:
    """Run the complete daily pipeline once."""
    results = await scheduler.run_full_day()
    print(json.dumps({
        "status": "complete",
        "emails_sent": results.get("outbound", {}).get("sent_count", 0),
        "competitor_scans": len(results.get("competitive", [])),
        "content_pieces": len(results.get("content", [])),
    }, indent=2))


async def cmd_outbound(scheduler: GTMMachineScheduler) -> None:
    """Run outbound pipeline only."""
    results = await scheduler.run_outbound_pipeline()
    print(json.dumps({
        "signals_detected": len(results.get("signals", [])),
        "sent": results.get("sent_count", 0),
        "errors": results.get("errors", []),
    }, indent=2))


async def cmd_competitive(scheduler: GTMMachineScheduler) -> None:
    """Run competitive intelligence scan."""
    results = await scheduler.run_competitive_intelligence()
    for intel in results:
        print(f"\nCompetitor: {intel.get('competitor_name')}")
        print(f"Positioning: {intel.get('positioning', 'N/A')[:100]}")
        print(f"Changes: {len(intel.get('recent_changes', []))}")


async def cmd_content(scheduler: GTMMachineScheduler) -> None:
    """Generate today's content."""
    results = await scheduler.run_content_generation()
    for content in results:
        print(f"\n--- {content.get('type')} ---")
        print(content.get("body", "")[:300])


async def cmd_serve(scheduler: GTMMachineScheduler) -> None:
    """Start continuous scheduler."""
    log.info("gtm_machine_starting", mode="production")
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, scheduler.run_blocking)
    await asyncio.Event().wait()  # Run forever


def build_scheduler() -> GTMMachineScheduler:
    """Build the scheduler with configuration from settings."""
    # These would typically come from a config file or database
    competitors = [
        {"name": "Drata", "domain": "drata.com"},
        {"name": "Vanta", "domain": "vanta.com"},
        {"name": "Secureframe", "domain": "secureframe.com"},
    ]

    return GTMMachineScheduler(
        competitors=competitors,
        signal_keywords=settings.icp_titles,
    )


async def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "run-once"
    scheduler = build_scheduler()

    commands = {
        "run-once": cmd_run_once,
        "serve": cmd_serve,
        "outbound": cmd_outbound,
        "competitive": cmd_competitive,
        "content": cmd_content,
    }

    if command not in commands:
        print(f"Unknown command: {command}")
        print(f"Available: {', '.join(commands.keys())}")
        sys.exit(1)

    await commands[command](scheduler)


if __name__ == "__main__":
    asyncio.run(main())
