"""
Outbound Pipeline Workflow

Step-by-step documentation and execution of the outbound workflow.
This module provides explicit workflow steps and can be used
independently of LangGraph for simpler execution contexts.

DAILY OUTBOUND TIMELINE:
  06:00  detect_buying_signals()
  07:00  research_accounts()
  08:00  discover_contacts()
  09:00  generate_messages()
  10:00  send_outreach()
  14:00  analyze_responses()
  17:00  update_playbooks()
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import structlog

from agents.signal_agent import SignalAgent
from agents.account_research_agent import AccountResearchAgent
from agents.contact_discovery_agent import ContactDiscoveryAgent
from agents.message_generation_agent import MessageGenerationAgent
from agents.response_analysis_agent import ResponseAnalysisAgent
from config.settings import settings

log = structlog.get_logger("outbound_workflow")


class OutboundWorkflow:
    """
    Step-by-step outbound pipeline execution.

    Usage:
        workflow = OutboundWorkflow()
        results = await workflow.run_daily_pipeline()
    """

    def __init__(self):
        self.signal_agent = SignalAgent()
        self.account_agent = AccountResearchAgent()
        self.contact_agent = ContactDiscoveryAgent()
        self.message_agent = MessageGenerationAgent()
        self.response_agent = ResponseAnalysisAgent()

    async def run_daily_pipeline(
        self,
        keywords: list[str] | None = None,
        max_accounts_per_run: int = 20,
    ) -> dict[str, Any]:
        """Execute the complete daily outbound pipeline."""

        log.info("outbound_pipeline_start", time=datetime.utcnow().isoformat())
        pipeline_results: dict[str, Any] = {
            "signals": [],
            "accounts_researched": [],
            "contacts_found": [],
            "messages_generated": [],
            "messages_sent": 0,
            "errors": [],
        }

        # ── STEP 1: Detect Buying Signals ──────────────────────────────
        log.info("step_1_detect_signals")
        signal_result = await self.signal_agent.run({
            "keywords": keywords or settings.icp_titles,
            "competitors": [],
        })
        signals = signal_result.get("signals", [])
        pipeline_results["signals"] = signals
        log.info("signals_detected", count=len(signals))

        if not signals:
            log.warning("no_signals_detected_today")
            return pipeline_results

        # ── STEP 2: Research Accounts ──────────────────────────────────
        log.info("step_2_research_accounts")
        accounts_to_research = signals[:max_accounts_per_run]
        account_tasks = []

        for signal in accounts_to_research:
            domain = signal.get("metadata", {}).get("company_domain", "")
            if domain:
                account_tasks.append(self.account_agent.run({
                    "domain": domain,
                    "company_name": signal.get("metadata", {}).get("company_name", domain),
                    "signals": [signal],
                }))

        account_results = await asyncio.gather(*account_tasks, return_exceptions=True)

        accounts = []
        for i, result in enumerate(account_results):
            if isinstance(result, Exception):
                log.error("account_research_failed", error=str(result))
                pipeline_results["errors"].append(str(result))
            elif result:
                account = result.get("account", {})
                if account and account.get("icp_score", 0) >= 0.6:
                    accounts.append(account)

        pipeline_results["accounts_researched"] = accounts
        log.info("accounts_researched", count=len(accounts), qualified=len(accounts))

        # ── STEP 3: Discover Contacts ──────────────────────────────────
        log.info("step_3_discover_contacts")
        contact_tasks = [
            self.contact_agent.run({"account": acct})
            for acct in accounts
        ]
        contact_results = await asyncio.gather(*contact_tasks, return_exceptions=True)

        account_contact_pairs = []
        for account, contact_result in zip(accounts, contact_results):
            if isinstance(contact_result, Exception):
                log.error("contact_discovery_failed", error=str(contact_result))
                continue
            contacts = contact_result.get("contacts", [])
            primary_id = contact_result.get("primary_contact_id")
            primary = next(
                (c for c in contacts if c["id"] == primary_id),
                contacts[0] if contacts else None,
            )
            if primary:
                account_contact_pairs.append((account, primary, contacts))
                pipeline_results["contacts_found"].append(primary)

        log.info("contacts_found", count=len(account_contact_pairs))

        # ── STEP 4: Generate Messages ──────────────────────────────────
        log.info("step_4_generate_messages")
        message_tasks = []
        for account, primary_contact, _ in account_contact_pairs:
            # Find the signal associated with this account
            signal = next(
                (s for s in signals
                 if s.get("metadata", {}).get("company_domain") == account.get("domain")),
                signals[0] if signals else {},
            )
            message_tasks.append(self.message_agent.run({
                "account": account,
                "contact": primary_contact,
                "signal": signal,
                "channel": "email",
                "sequence_step": 1,
            }))

        message_results = await asyncio.gather(*message_tasks, return_exceptions=True)

        send_queue = []
        for (account, contact, _), msg_result in zip(account_contact_pairs, message_results):
            if isinstance(msg_result, Exception):
                log.error("message_generation_failed", error=str(msg_result))
                continue
            messages = msg_result.get("messages", [])
            if messages:
                best = messages[0]  # Take variant A (or winner from experiment)
                send_queue.append((account, contact, best))
                pipeline_results["messages_generated"].append(best)

        log.info("messages_generated", count=len(send_queue))

        # ── STEP 5: Queue for Sending ──────────────────────────────────
        # Messages requiring approval are sent to Slack
        # Auto-approved messages go directly to Smartlead
        log.info("step_5_queue_outreach")
        from tools.outreach import smartlead, slack

        for account, contact, message in send_queue:
            try:
                if message.get("requires_human_approval"):
                    await slack.request_approval(
                        message_id=message.get("id", ""),
                        contact_name=f"{contact.get('first_name', '')} {contact.get('last_name', '')}",
                        company_name=account.get("name", ""),
                        email_subject=message.get("subject", ""),
                        email_body=message.get("body", ""),
                    )
                else:
                    if contact.get("email"):
                        await smartlead.add_lead(
                            campaign_id=message.get("campaign_id", "default"),
                            email=contact["email"],
                            first_name=contact.get("first_name", ""),
                            last_name=contact.get("last_name", ""),
                            variables={
                                "company_name": account.get("name", ""),
                                "custom_intro": message.get("body", "")[:500],
                            },
                        )
                        pipeline_results["messages_sent"] += 1
            except Exception as e:
                log.error("send_failed", error=str(e))
                pipeline_results["errors"].append(str(e))

        log.info(
            "outbound_pipeline_complete",
            sent=pipeline_results["messages_sent"],
            pending_approval=sum(
                1 for _, _, m in send_queue if m.get("requires_human_approval")
            ),
        )
        return pipeline_results
