"""
LangGraph Orchestration Layer

Defines the stateful workflow graph that coordinates all agents:

OUTBOUND PIPELINE:
  signals → account_research → contact_discovery → message_generation
  → approval_gate → outbound_execution → response_tracking

LEARNING LOOP:
  response_analysis → learning_engine → playbook_update

INBOUND LOOP:
  trend_detection → content_generation → approval → scheduling → tracking

COMPETITIVE LOOP:
  competitor_scraping → change_detection → battle_card_update → narrative_update
"""

from __future__ import annotations

import asyncio
from typing import Annotated, Any, TypedDict

import structlog
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages

from agents.signal_agent import SignalAgent
from agents.account_research_agent import AccountResearchAgent
from agents.contact_discovery_agent import ContactDiscoveryAgent
from agents.message_generation_agent import MessageGenerationAgent
from agents.response_analysis_agent import ResponseAnalysisAgent
from agents.founder_briefing_agent import FounderBriefingAgent
from competitive_intel.monitor import CompetitorMonitor
from content_engine.engine import ContentEngine
from experiments.engine import ExperimentEngine, LearningEngine
from tools.outreach import smartlead, slack
from data_models.schemas import MessageStatus, OutreachChannel

log = structlog.get_logger("orchestration")


# ---------------------------------------------------------------------------
# State Types
# ---------------------------------------------------------------------------

class OutboundState(TypedDict):
    """State that flows through the outbound pipeline graph."""
    # Input
    signal_keywords: list[str]
    competitor_domains: list[str]
    target_domains: list[str]

    # Detected signals
    signals: list[dict[str, Any]]
    current_signal: dict[str, Any]

    # Account & contact data
    account: dict[str, Any]
    contacts: list[dict[str, Any]]
    primary_contact: dict[str, Any]

    # Messages
    message_variants: list[dict[str, Any]]
    selected_message: dict[str, Any]

    # Execution
    requires_approval: bool
    approval_status: str  # "pending", "approved", "rejected"
    sent_count: int

    # Errors
    errors: list[str]


class ResponseState(TypedDict):
    """State for response analysis pipeline."""
    message: dict[str, Any]
    reply_text: str
    contact: dict[str, Any]
    account: dict[str, Any]
    analysis: dict[str, Any]
    action_taken: str


# ---------------------------------------------------------------------------
# Node Functions
# ---------------------------------------------------------------------------

signal_agent = SignalAgent()
account_agent = AccountResearchAgent()
contact_agent = ContactDiscoveryAgent()
message_agent = MessageGenerationAgent()
response_agent = ResponseAnalysisAgent()
briefing_agent = FounderBriefingAgent()
competitor_monitor = CompetitorMonitor()
content_engine = ContentEngine()
experiment_engine = ExperimentEngine()
learning_engine = LearningEngine()


async def detect_signals_node(state: OutboundState) -> OutboundState:
    """Node: Detect buying signals from multiple sources."""
    log.info("node_detect_signals")
    try:
        result = await signal_agent.run({
            "keywords": state.get("signal_keywords", []),
            "competitors": state.get("competitor_domains", []),
        })
        state["signals"] = result.get("signals", [])
        log.info("signals_detected", count=len(state["signals"]))
    except Exception as e:
        log.error("signal_detection_error", error=str(e))
        state["errors"] = state.get("errors", []) + [f"signal_detection: {e}"]
        state["signals"] = []
    return state


async def research_account_node(state: OutboundState) -> OutboundState:
    """Node: Deep-research the account tied to the current signal."""
    log.info("node_research_account")
    signal = state.get("current_signal", {})
    if not signal:
        if state.get("signals"):
            signal = state["signals"][0]
            state["current_signal"] = signal
        else:
            return state

    domain = signal.get("metadata", {}).get("company_domain", "")
    if not domain:
        return state

    try:
        result = await account_agent.run({
            "domain": domain,
            "company_name": signal.get("metadata", {}).get("company_name", domain),
            "signals": [signal],
        })
        state["account"] = result.get("account", {})
    except Exception as e:
        log.error("account_research_error", error=str(e))
        state["errors"] = state.get("errors", []) + [f"account_research: {e}"]
    return state


async def discover_contacts_node(state: OutboundState) -> OutboundState:
    """Node: Find and enrich target contacts at the account."""
    log.info("node_discover_contacts")
    account = state.get("account", {})
    if not account:
        return state

    try:
        result = await contact_agent.run({"account": account})
        state["contacts"] = result.get("contacts", [])
        primary_id = result.get("primary_contact_id")
        state["primary_contact"] = next(
            (c for c in state["contacts"] if c["id"] == primary_id),
            state["contacts"][0] if state["contacts"] else {},
        )
    except Exception as e:
        log.error("contact_discovery_error", error=str(e))
        state["errors"] = state.get("errors", []) + [f"contact_discovery: {e}"]
    return state


async def generate_messages_node(state: OutboundState) -> OutboundState:
    """Node: Generate personalized message variants."""
    log.info("node_generate_messages")
    account = state.get("account", {})
    contact = state.get("primary_contact", {})
    signal = state.get("current_signal", {})

    if not account or not contact:
        return state

    try:
        result = await message_agent.run({
            "account": account,
            "contact": contact,
            "signal": signal,
            "channel": "email",
            "sequence_step": 1,
        })
        state["message_variants"] = result.get("messages", [])

        # Pick best variant (variant A by default, or winner from experiments)
        state["selected_message"] = (
            state["message_variants"][0] if state["message_variants"] else {}
        )
        state["requires_approval"] = state["selected_message"].get("requires_human_approval", True)
    except Exception as e:
        log.error("message_generation_error", error=str(e))
        state["errors"] = state.get("errors", []) + [f"message_generation: {e}"]
    return state


async def approval_gate_node(state: OutboundState) -> OutboundState:
    """Node: Human approval gate for messages requiring review."""
    log.info("node_approval_gate")
    message = state.get("selected_message", {})

    if not state.get("requires_approval"):
        state["approval_status"] = "auto_approved"
        return state

    contact = state.get("primary_contact", {})
    account = state.get("account", {})

    try:
        await slack.request_approval(
            message_id=message.get("id", ""),
            contact_name=f"{contact.get('first_name', '')} {contact.get('last_name', '')}",
            company_name=account.get("name", ""),
            email_subject=message.get("subject", ""),
            email_body=message.get("body", ""),
        )
        state["approval_status"] = "pending"
    except Exception as e:
        log.error("approval_gate_error", error=str(e))
        state["approval_status"] = "error"

    return state


async def send_outreach_node(state: OutboundState) -> OutboundState:
    """Node: Execute the outreach via Smartlead or LinkedIn."""
    log.info("node_send_outreach")
    message = state.get("selected_message", {})
    contact = state.get("primary_contact", {})
    approval = state.get("approval_status", "pending")

    if approval not in ("auto_approved", "approved"):
        log.info("outreach_skipped_pending_approval")
        return state

    if not message or not contact.get("email"):
        return state

    try:
        channel = message.get("channel", "email")
        if channel == OutreachChannel.EMAIL.value:
            # Add to Smartlead campaign
            await smartlead.add_lead(
                campaign_id=message.get("campaign_id", "default"),
                email=contact["email"],
                first_name=contact.get("first_name", ""),
                last_name=contact.get("last_name", ""),
                variables={
                    "company_name": state.get("account", {}).get("name", ""),
                    "custom_intro": message.get("body", "")[:500],
                },
            )
            state["sent_count"] = state.get("sent_count", 0) + 1
            log.info("outreach_sent", email=contact["email"])
    except Exception as e:
        log.error("send_outreach_error", error=str(e))
        state["errors"] = state.get("errors", []) + [f"send_outreach: {e}"]

    return state


# ---------------------------------------------------------------------------
# Routing Functions
# ---------------------------------------------------------------------------

def route_after_signals(state: OutboundState) -> str:
    """Route: if signals found, continue; else end."""
    if state.get("signals"):
        return "research_account"
    return END


def route_after_messages(state: OutboundState) -> str:
    """Route: go to approval gate or directly to send."""
    if state.get("requires_approval"):
        return "approval_gate"
    return "send_outreach"


def route_after_approval(state: OutboundState) -> str:
    """Route: send if approved, end if rejected."""
    status = state.get("approval_status", "pending")
    if status in ("auto_approved", "approved"):
        return "send_outreach"
    return END


# ---------------------------------------------------------------------------
# Graph Construction
# ---------------------------------------------------------------------------

def build_outbound_graph() -> StateGraph:
    """Build the outbound pipeline LangGraph."""
    graph = StateGraph(OutboundState)

    # Add nodes
    graph.add_node("detect_signals", detect_signals_node)
    graph.add_node("research_account", research_account_node)
    graph.add_node("discover_contacts", discover_contacts_node)
    graph.add_node("generate_messages", generate_messages_node)
    graph.add_node("approval_gate", approval_gate_node)
    graph.add_node("send_outreach", send_outreach_node)

    # Entry point
    graph.set_entry_point("detect_signals")

    # Edges
    graph.add_conditional_edges("detect_signals", route_after_signals)
    graph.add_edge("research_account", "discover_contacts")
    graph.add_edge("discover_contacts", "generate_messages")
    graph.add_conditional_edges("generate_messages", route_after_messages)
    graph.add_conditional_edges("approval_gate", route_after_approval)
    graph.add_edge("send_outreach", END)

    return graph.compile()


def build_response_graph() -> StateGraph:
    """Build the response analysis pipeline."""

    async def analyze_response_node(state: ResponseState) -> ResponseState:
        result = await response_agent.run({
            "message": state["message"],
            "reply_text": state["reply_text"],
            "contact": state["contact"],
            "account": state["account"],
        })
        state["analysis"] = result.get("analysis", {})
        state["action_taken"] = result.get("action_taken", "")
        return state

    graph = StateGraph(ResponseState)
    graph.add_node("analyze_response", analyze_response_node)
    graph.set_entry_point("analyze_response")
    graph.add_edge("analyze_response", END)
    return graph.compile()


# Pre-compiled graphs
outbound_graph = build_outbound_graph()
response_graph = build_response_graph()
