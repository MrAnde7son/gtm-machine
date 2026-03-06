"""
SQLAlchemy ORM models and database session management.
Uses async Postgres with pgvector for semantic memory.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey,
    Integer, String, Text, JSON, Index,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, relationship

from config.settings import settings


# ---------------------------------------------------------------------------
# Engine + Session Factory
# ---------------------------------------------------------------------------

engine = create_async_engine(
    settings.database.url,
    pool_size=settings.database.pool_size,
    echo=settings.database.echo,
    future=True,
)

AsyncSessionFactory = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def get_session() -> AsyncSession:
    async with AsyncSessionFactory() as session:
        yield session


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# ORM Models
# ---------------------------------------------------------------------------

class AccountORM(Base):
    __tablename__ = "accounts"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False, index=True)
    domain = Column(String, nullable=False, unique=True, index=True)
    industry = Column(String, index=True)
    employee_count = Column(Integer)
    employee_range = Column(String)
    headquarters = Column(String)
    country = Column(String, index=True)
    description = Column(Text)
    research_summary = Column(Text)
    icp_score = Column(Float, index=True)
    crm_id = Column(String, index=True)
    linkedin_url = Column(String)
    pain_points = Column(JSON, default=list)
    recent_news = Column(JSON, default=list)
    tech_stack = Column(JSON, default=list)
    funding = Column(JSON)
    tags = Column(JSON, default=list)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    contacts = relationship("ContactORM", back_populates="account")
    signals = relationship("SignalORM", back_populates="account")


class ContactORM(Base):
    __tablename__ = "contacts"

    id = Column(String, primary_key=True)
    account_id = Column(String, ForeignKey("accounts.id"), index=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    email = Column(String, index=True)
    email_verified = Column(Boolean, default=False)
    title = Column(String, index=True)
    seniority = Column(String, index=True)
    department = Column(String)
    linkedin_url = Column(String)
    linkedin_id = Column(String, index=True)
    buying_role = Column(String)
    crm_id = Column(String, index=True)
    persona_label = Column(String)
    persona_summary = Column(Text)
    do_not_contact = Column(Boolean, default=False, index=True)
    opted_out = Column(Boolean, default=False, index=True)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    account = relationship("AccountORM", back_populates="contacts")
    messages = relationship("MessageORM", back_populates="contact")


class SignalORM(Base):
    __tablename__ = "signals"

    id = Column(String, primary_key=True)
    account_id = Column(String, ForeignKey("accounts.id"), index=True)
    contact_id = Column(String, index=True)
    signal_type = Column(String, index=True)
    strength = Column(String, index=True)
    title = Column(String)
    description = Column(Text)
    source_url = Column(String)
    source_name = Column(String)
    raw_data = Column(JSON, default=dict)
    relevance_score = Column(Float, index=True)
    urgency_score = Column(Float)
    detected_at = Column(DateTime, default=datetime.utcnow, index=True)
    acted_upon = Column(Boolean, default=False, index=True)
    action_taken = Column(String)
    metadata_ = Column("metadata", JSON, default=dict)

    account = relationship("AccountORM", back_populates="signals")

    __table_args__ = (
        Index("ix_signals_unacted", "acted_upon", "detected_at"),
    )


class MessageORM(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True)
    campaign_id = Column(String, ForeignKey("campaigns.id"), index=True)
    account_id = Column(String, ForeignKey("accounts.id"), index=True)
    contact_id = Column(String, ForeignKey("contacts.id"), index=True)
    signal_id = Column(String, ForeignKey("signals.id"), index=True)
    channel = Column(String, index=True)
    sequence_step = Column(Integer, default=1)
    playbook_id = Column(String, index=True)
    variant_id = Column(String, index=True)
    subject = Column(String)
    body = Column(Text)
    personalization_score = Column(Float)
    status = Column(String, default="draft", index=True)
    scheduled_at = Column(DateTime, index=True)
    sent_at = Column(DateTime)
    opened_at = Column(DateTime)
    replied_at = Column(DateTime)
    reply_text = Column(Text)
    reply_classification = Column(String, index=True)
    sentiment_score = Column(Float)
    requires_human_approval = Column(Boolean, default=False)
    approved_by = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    metadata_ = Column("metadata", JSON, default=dict)

    contact = relationship("ContactORM", back_populates="messages")
    campaign = relationship("CampaignORM", back_populates="messages")


class CampaignORM(Base):
    __tablename__ = "campaigns"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text)
    playbook_id = Column(String)
    signal_trigger = Column(String)
    active = Column(Boolean, default=True, index=True)
    smartlead_campaign_id = Column(String)
    experiment_id = Column(String)
    total_prospects = Column(Integer, default=0)
    emails_sent = Column(Integer, default=0)
    opens = Column(Integer, default=0)
    replies = Column(Integer, default=0)
    positive_replies = Column(Integer, default=0)
    meetings_booked = Column(Integer, default=0)
    open_rate = Column(Float, default=0.0)
    reply_rate = Column(Float, default=0.0)
    meeting_rate = Column(Float, default=0.0)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages = relationship("MessageORM", back_populates="campaign")


class ExperimentORM(Base):
    __tablename__ = "experiments"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    hypothesis = Column(Text)
    variable_tested = Column(String, index=True)
    campaign_id = Column(String)
    playbook_id = Column(String)
    status = Column(String, default="running", index=True)
    variants = Column(JSON, default=list)
    primary_metric = Column(String, default="reply_rate")
    significance = Column(Float)
    winner_variant_id = Column(String)
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime)
    promoted_at = Column(DateTime)
    notes = Column(Text)
    metadata_ = Column("metadata", JSON, default=dict)


class CompetitorIntelORM(Base):
    __tablename__ = "competitor_intelligence"

    id = Column(String, primary_key=True)
    competitor_name = Column(String, nullable=False, index=True)
    domain = Column(String, unique=True, index=True)
    last_scraped_at = Column(DateTime)
    positioning = Column(Text)
    key_features = Column(JSON, default=list)
    weaknesses = Column(JSON, default=list)
    strengths = Column(JSON, default=list)
    recent_changes = Column(JSON, default=list)
    customer_reviews_negative = Column(JSON, default=list)
    battle_card = Column(Text)
    counter_narrative = Column(Text)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ContentORM(Base):
    __tablename__ = "content"

    id = Column(String, primary_key=True)
    type = Column(String, index=True)
    title = Column(String)
    body = Column(Text)
    hook = Column(Text)
    topic = Column(String, index=True)
    platform = Column(String, index=True)
    keywords = Column(JSON, default=list)
    scheduled_at = Column(DateTime, index=True)
    published_at = Column(DateTime)
    performance = Column(JSON)
    approved = Column(Boolean, default=False)
    approved_by = Column(String)
    generated_by_agent = Column(String)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class PlaybookORM(Base):
    __tablename__ = "playbooks"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, index=True)
    description = Column(Text)
    signal_triggers = Column(JSON, default=list)
    target_personas = Column(JSON, default=list)
    target_industries = Column(JSON, default=list)
    steps = Column(JSON, default=list)
    win_rate = Column(Float, default=0.0)
    version = Column(Integer, default=1)
    is_active = Column(Boolean, default=True, index=True)
    promoted_from_experiment = Column(String)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ---------------------------------------------------------------------------
# Table creation helper (dev only; use Alembic in production)
# ---------------------------------------------------------------------------

async def create_all_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
