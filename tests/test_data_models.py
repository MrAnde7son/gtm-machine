"""Tests for data model schemas."""

import pytest
from datetime import datetime

from data_models.schemas import (
    Account, Contact, Signal, Message, Campaign, Experiment,
    Playbook, CompetitorIntelligence, Content, ResponseAnalysis,
    SignalType, SignalStrength, OutreachChannel, MessageStatus,
    ReplyClassification, ContentType, ExperimentStatus, PlaybookType,
    ExperimentVariant, PlaybookStep,
)


def test_account_creation():
    account = Account(
        name="Acme Corp",
        domain="acme.com",
        industry="fintech",
        employee_count=200,
    )
    assert account.name == "Acme Corp"
    assert account.domain == "acme.com"
    assert account.id is not None
    assert account.icp_score is None


def test_account_icp_score_validation():
    account = Account(
        name="Test Co",
        domain="test.com",
        icp_score=0.85,
        pain_points=["compliance overhead", "manual evidence collection"],
    )
    assert account.icp_score == 0.85
    assert len(account.pain_points) == 2


def test_contact_creation():
    contact = Contact(
        account_id="acct-123",
        first_name="Jane",
        last_name="Smith",
        email="jane@acme.com",
        title="VP of Security",
        seniority="vp",
        buying_role="decision_maker",
    )
    assert contact.first_name == "Jane"
    assert not contact.do_not_contact
    assert not contact.opted_out


def test_signal_creation():
    signal = Signal(
        account_id="acct-123",
        signal_type=SignalType.JOB_POSTING,
        strength=SignalStrength.HIGH,
        title="Hiring CISO",
        description="Company posted a CISO job - indicates security investment",
        relevance_score=0.9,
        urgency_score=0.8,
    )
    assert signal.signal_type == SignalType.JOB_POSTING
    assert not signal.acted_upon


def test_message_creation():
    msg = Message(
        account_id="acct-123",
        contact_id="contact-456",
        channel=OutreachChannel.EMAIL,
        sequence_step=1,
        subject="Quick question about your compliance workflow",
        body="Hi Jane, I noticed Acme is hiring a new CISO...",
        status=MessageStatus.DRAFT,
    )
    assert msg.status == MessageStatus.DRAFT
    assert msg.sequence_step == 1
    assert msg.requires_human_approval is False


def test_experiment_creation():
    exp = Experiment(
        name="Subject line test - curiosity vs specificity",
        hypothesis="Specific subject lines beat curiosity-gap lines for VP Security",
        variable_tested="subject_line",
        variants=[
            ExperimentVariant(
                variant_id="v1",
                label="A",
                description="Curiosity: 'Quick question about your audit process'",
                is_control=True,
            ),
            ExperimentVariant(
                variant_id="v2",
                label="B",
                description="Specific: 'Cut Acme's SOC2 prep time by 70%'",
                is_control=False,
            ),
        ],
    )
    assert exp.status == ExperimentStatus.RUNNING
    assert len(exp.variants) == 2
    assert exp.variants[0].is_control


def test_playbook_creation():
    playbook = Playbook(
        name="Funding Round Trigger - CISO Outreach",
        type=PlaybookType.SIGNAL_BASED,
        signal_triggers=[SignalType.FUNDING_ROUND],
        target_personas=["CISO", "VP Security"],
        steps=[
            PlaybookStep(
                step=1,
                day_offset=0,
                channel=OutreachChannel.EMAIL,
                subject_template="Congrats on the {funding_round}, {first_name}",
                body_template="Hi {first_name}, saw {company_name} just raised {amount}...",
            ),
            PlaybookStep(
                step=2,
                day_offset=3,
                channel=OutreachChannel.EMAIL,
                body_template="Following up on my note from last week...",
            ),
        ],
    )
    assert len(playbook.steps) == 2
    assert playbook.is_active


def test_competitor_intelligence():
    intel = CompetitorIntelligence(
        competitor_name="SecurityVendor",
        domain="securityvendor.com",
        positioning="All-in-one GRC platform for enterprise",
        key_features=["risk management", "vendor assessment", "audit management"],
        weaknesses=["Complex UI", "Slow implementation", "Poor API docs"],
    )
    assert intel.competitor_name == "SecurityVendor"
    assert len(intel.weaknesses) == 3


def test_response_analysis():
    analysis = ResponseAnalysis(
        message_id="msg-123",
        contact_id="contact-456",
        account_id="acct-789",
        raw_reply="Thanks for reaching out! We're actually evaluating vendors now. Let's schedule a call.",
        classification=ReplyClassification.POSITIVE,
        sentiment_score=0.8,
        intent_signals=["currently evaluating", "schedule a call"],
        requires_human=True,
    )
    assert analysis.classification == ReplyClassification.POSITIVE
    assert analysis.sentiment_score == 0.8
    assert analysis.requires_human


def test_content_creation():
    content = Content(
        type=ContentType.LINKEDIN_POST,
        body="Most security teams are drowning in compliance work...",
        hook="Why your compliance process is costing you engineers",
        topic="security compliance automation",
        platform="linkedin",
        keywords=["security", "compliance", "automation"],
    )
    assert not content.approved
    assert content.platform == "linkedin"
