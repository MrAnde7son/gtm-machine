"""
Core Pydantic data models for the GTM Machine.

All data flowing through agents is validated against these schemas,
providing type safety and clear contracts between components.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class SignalType(str, Enum):
    JOB_POSTING = "job_posting"
    FUNDING_ROUND = "funding_round"
    LEADERSHIP_CHANGE = "leadership_change"
    PRODUCT_LAUNCH = "product_launch"
    TECH_STACK_CHANGE = "tech_stack_change"
    COMPETITOR_CHURN = "competitor_churn"
    LINKEDIN_ACTIVITY = "linkedin_activity"
    NEWS_MENTION = "news_mention"
    G2_REVIEW = "g2_review"
    WEBSITE_VISIT = "website_visit"
    CONTENT_ENGAGEMENT = "content_engagement"


class SignalStrength(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class OutreachChannel(str, Enum):
    EMAIL = "email"
    LINKEDIN_MESSAGE = "linkedin_message"
    LINKEDIN_CONNECT = "linkedin_connect"
    LINKEDIN_INMAIL = "linkedin_inmail"
    TWITTER = "twitter"
    COLD_CALL = "cold_call"


class MessageStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    CLICKED = "clicked"
    REPLIED = "replied"
    BOUNCED = "bounced"
    UNSUBSCRIBED = "unsubscribed"
    MEETING_BOOKED = "meeting_booked"


class ReplyClassification(str, Enum):
    POSITIVE = "positive"           # Interested, wants to learn more
    MEETING_REQUEST = "meeting_request"
    OBJECTION_PRICE = "objection_price"
    OBJECTION_TIMING = "objection_timing"
    OBJECTION_COMPETITION = "objection_competition"
    OBJECTION_NO_NEED = "objection_no_need"
    REFERRAL = "referral"           # Referred to another person
    OUT_OF_OFFICE = "out_of_office"
    NEGATIVE = "negative"           # Not interested
    UNSUBSCRIBE = "unsubscribe"


class ContentType(str, Enum):
    LINKEDIN_POST = "linkedin_post"
    BLOG_ARTICLE = "blog_article"
    TWITTER_THREAD = "twitter_thread"
    CASE_STUDY = "case_study"
    RESEARCH_REPORT = "research_report"
    NEWSLETTER = "newsletter"


class ExperimentStatus(str, Enum):
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    WINNER_PROMOTED = "winner_promoted"


class PlaybookType(str, Enum):
    EMAIL_SEQUENCE = "email_sequence"
    LINKEDIN_SEQUENCE = "linkedin_sequence"
    MULTICHANNEL = "multichannel"
    COMPETITOR_DISPLACEMENT = "competitor_displacement"
    SIGNAL_BASED = "signal_based"


# ---------------------------------------------------------------------------
# Account
# ---------------------------------------------------------------------------


class TechStack(BaseModel):
    category: str
    tools: list[str] = Field(default_factory=list)
    detected_at: datetime = Field(default_factory=datetime.utcnow)


class AccountFunding(BaseModel):
    round: str | None = None          # "Series B"
    amount_usd: int | None = None
    date: datetime | None = None
    investors: list[str] = Field(default_factory=list)


class Account(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    domain: str
    industry: str | None = None
    employee_count: int | None = None
    employee_range: str | None = None   # "201-500"
    revenue_usd: int | None = None
    headquarters: str | None = None
    country: str | None = None
    description: str | None = None
    value_proposition: str | None = None  # AI-generated 1-liner from research
    tech_stack: list[TechStack] = Field(default_factory=list)
    funding: AccountFunding | None = None
    linkedin_url: str | None = None
    crm_id: str | None = None          # HubSpot company ID
    icp_score: float | None = None     # 0-1 fit score
    pain_points: list[str] = Field(default_factory=list)
    recent_news: list[str] = Field(default_factory=list)
    job_postings: list[str] = Field(default_factory=list)
    competitors_used: list[str] = Field(default_factory=list)
    research_summary: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Contact
# ---------------------------------------------------------------------------


class ContactEnrichment(BaseModel):
    source: str        # "linkedin", "apollo", "clearbit"
    enriched_at: datetime = Field(default_factory=datetime.utcnow)
    confidence: float = 0.0


class Contact(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    account_id: str
    first_name: str
    last_name: str
    email: str | None = None
    email_verified: bool = False
    phone: str | None = None
    title: str | None = None
    seniority: str | None = None       # "vp", "director", "manager", "c-suite"
    department: str | None = None
    linkedin_url: str | None = None
    linkedin_id: str | None = None
    twitter_handle: str | None = None
    location: str | None = None
    bio: str | None = None
    recent_posts: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    shared_connections: list[str] = Field(default_factory=list)
    buying_role: str | None = None     # "champion", "decision_maker", "influencer", "blocker"
    crm_id: str | None = None
    enrichment: ContactEnrichment | None = None
    persona_label: str | None = None   # "Security-Conscious CTO"
    persona_summary: str | None = None # AI-generated based on research
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    do_not_contact: bool = False
    opted_out: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Signal
# ---------------------------------------------------------------------------


class Signal(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    account_id: str | None = None
    contact_id: str | None = None
    signal_type: SignalType
    strength: SignalStrength
    title: str
    description: str
    source_url: str | None = None
    source_name: str | None = None
    raw_data: dict[str, Any] = Field(default_factory=dict)
    relevance_score: float = 0.0       # 0-1 how relevant to ICP
    urgency_score: float = 0.0         # 0-1 time sensitivity
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime | None = None
    acted_upon: bool = False
    action_taken: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Message / Outreach
# ---------------------------------------------------------------------------


class MessageVariant(BaseModel):
    """A single A/B variant of a message."""
    variant_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    label: str                          # "A", "B", "control"
    subject: str | None = None
    body: str
    cta: str | None = None
    hook: str | None = None             # Opening hook label
    pain_frame: str | None = None


class Message(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    campaign_id: str | None = None
    account_id: str
    contact_id: str
    signal_id: str | None = None       # Signal that triggered this message
    channel: OutreachChannel
    sequence_step: int = 1
    playbook_id: str | None = None
    variant_id: str | None = None      # Which A/B variant was used
    subject: str | None = None
    body: str
    personalization_tokens: dict[str, str] = Field(default_factory=dict)
    personalization_score: float = 0.0  # 0-1 how personalized
    status: MessageStatus = MessageStatus.DRAFT
    scheduled_at: datetime | None = None
    sent_at: datetime | None = None
    opened_at: datetime | None = None
    clicked_at: datetime | None = None
    replied_at: datetime | None = None
    reply_text: str | None = None
    reply_classification: ReplyClassification | None = None
    sentiment_score: float | None = None
    objections: list[str] = Field(default_factory=list)
    requires_human_approval: bool = False
    approved_by: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Campaign
# ---------------------------------------------------------------------------


class Campaign(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str | None = None
    playbook_id: str | None = None
    signal_trigger: SignalType | None = None
    target_industry: str | None = None
    target_titles: list[str] = Field(default_factory=list)
    channels: list[OutreachChannel] = Field(default_factory=list)
    sequence_days: list[int] = Field(default_factory=list)  # [0, 3, 7, 14]
    active: bool = True
    smartlead_campaign_id: str | None = None
    experiment_id: str | None = None
    total_prospects: int = 0
    emails_sent: int = 0
    opens: int = 0
    replies: int = 0
    positive_replies: int = 0
    meetings_booked: int = 0
    open_rate: float = 0.0
    reply_rate: float = 0.0
    positive_reply_rate: float = 0.0
    meeting_rate: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Experiment
# ---------------------------------------------------------------------------


class ExperimentVariant(BaseModel):
    variant_id: str
    label: str
    description: str
    sample_size: int = 0
    conversions: int = 0
    conversion_rate: float = 0.0
    is_control: bool = False
    is_winner: bool = False


class Experiment(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    hypothesis: str
    variable_tested: str   # "subject_line", "hook", "pain_frame", "cta", "persona"
    campaign_id: str | None = None
    playbook_id: str | None = None
    status: ExperimentStatus = ExperimentStatus.RUNNING
    variants: list[ExperimentVariant] = Field(default_factory=list)
    primary_metric: str = "reply_rate"
    significance: float | None = None
    winner_variant_id: str | None = None
    started_at: datetime = Field(default_factory=datetime.utcnow)
    ended_at: datetime | None = None
    promoted_at: datetime | None = None
    min_sample_size: int = 50
    notes: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Playbook
# ---------------------------------------------------------------------------


class PlaybookStep(BaseModel):
    step: int
    day_offset: int
    channel: OutreachChannel
    subject_template: str | None = None
    body_template: str
    cta_template: str | None = None
    condition: str | None = None  # e.g. "opened_previous" – skip logic


class Playbook(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    type: PlaybookType
    description: str | None = None
    signal_triggers: list[SignalType] = Field(default_factory=list)
    target_personas: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    steps: list[PlaybookStep] = Field(default_factory=list)
    win_rate: float = 0.0
    version: int = 1
    is_active: bool = True
    promoted_from_experiment: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Competitive Intelligence
# ---------------------------------------------------------------------------


class CompetitorChange(BaseModel):
    change_type: str    # "pricing", "feature", "positioning", "hire", "customer_win"
    description: str
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    source_url: str | None = None
    severity: str = "medium"   # "low", "medium", "high"
    action_items: list[str] = Field(default_factory=list)


class CompetitorIntelligence(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    competitor_name: str
    domain: str
    last_scraped_at: datetime | None = None
    positioning: str | None = None         # Current positioning statement
    key_features: list[str] = Field(default_factory=list)
    pricing_model: str | None = None
    target_icp: str | None = None
    weaknesses: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    recent_changes: list[CompetitorChange] = Field(default_factory=list)
    customer_reviews_negative: list[str] = Field(default_factory=list)
    customer_reviews_positive: list[str] = Field(default_factory=list)
    battle_card: str | None = None         # AI-generated battle card
    counter_narrative: str | None = None
    displacement_campaign_id: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------


class ContentPerformance(BaseModel):
    impressions: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    clicks: int = 0
    follows: int = 0
    engagement_rate: float = 0.0
    leads_attributed: int = 0
    measured_at: datetime = Field(default_factory=datetime.utcnow)


class Content(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: ContentType
    title: str | None = None
    body: str
    hook: str | None = None
    cta: str | None = None
    topic: str | None = None
    keywords: list[str] = Field(default_factory=list)
    trend_source: str | None = None     # What trending topic inspired this
    platform: str | None = None         # "linkedin", "twitter", "blog"
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    performance: ContentPerformance | None = None
    experiment_id: str | None = None
    generated_by_agent: str | None = None
    approved: bool = False
    approved_by: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Response / Reply
# ---------------------------------------------------------------------------


class ResponseAnalysis(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    message_id: str
    contact_id: str
    account_id: str
    raw_reply: str
    classification: ReplyClassification
    sentiment_score: float     # -1 to 1
    objections: list[str] = Field(default_factory=list)
    intent_signals: list[str] = Field(default_factory=list)
    recommended_action: str | None = None
    requires_human: bool = False
    follow_up_message: str | None = None
    analyzed_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Founder Brief
# ---------------------------------------------------------------------------


class FounderBrief(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    period: str     # "2024-01-15"
    meetings_booked: int = 0
    emails_sent: int = 0
    reply_rate: float = 0.0
    positive_replies: int = 0
    top_signals: list[str] = Field(default_factory=list)
    top_performing_message: str | None = None
    experiments_concluded: list[str] = Field(default_factory=list)
    competitor_alerts: list[str] = Field(default_factory=list)
    actions_requiring_approval: list[dict[str, Any]] = Field(default_factory=list)
    recommended_decisions: list[str] = Field(default_factory=list)
    content_published: int = 0
    top_content_post: str | None = None
    summary: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
