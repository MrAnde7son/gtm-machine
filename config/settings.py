"""Central configuration for the GTM Machine."""

from __future__ import annotations

import os
from pydantic import BaseModel
from pydantic_settings import BaseSettings


class DatabaseSettings(BaseModel):
    url: str = os.getenv("DATABASE_URL", "postgresql+asyncpg://gtm:gtm@localhost:5432/gtm")
    pool_size: int = 10
    echo: bool = False


class RedisSettings(BaseModel):
    url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")


class VectorDBSettings(BaseModel):
    # pgvector extension on same Postgres instance
    collection_name: str = "gtm_embeddings"
    embedding_dimensions: int = 1536


class AnthropicSettings(BaseModel):
    api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    # Primary model for complex reasoning
    primary_model: str = "claude-sonnet-4-6"
    # Fast model for classification and scoring
    fast_model: str = "claude-haiku-4-5-20251001"
    max_tokens: int = 4096


class HubSpotSettings(BaseModel):
    api_key: str = os.getenv("HUBSPOT_API_KEY", "")
    portal_id: str = os.getenv("HUBSPOT_PORTAL_ID", "")


class SmartleadSettings(BaseModel):
    api_key: str = os.getenv("SMARTLEAD_API_KEY", "")
    base_url: str = "https://server.smartlead.ai/api/v1"


class ApifySettings(BaseModel):
    api_token: str = os.getenv("APIFY_API_TOKEN", "")


class LinkedInSettings(BaseModel):
    li_at_cookie: str = os.getenv("LINKEDIN_LI_AT", "")
    csrf_token: str = os.getenv("LINKEDIN_CSRF", "")


class SlackSettings(BaseModel):
    bot_token: str = os.getenv("SLACK_BOT_TOKEN", "")
    founder_channel: str = os.getenv("SLACK_FOUNDER_CHANNEL", "#gtm-alerts")
    approvals_channel: str = os.getenv("SLACK_APPROVALS_CHANNEL", "#gtm-approvals")


class ExperimentSettings(BaseModel):
    min_sample_size: int = 50
    significance_threshold: float = 0.05
    min_lift_to_promote: float = 0.10  # 10% relative lift required
    max_variants: int = 4


class OutboundSettings(BaseModel):
    daily_email_cap: int = 200
    daily_linkedin_cap: int = 50
    follow_up_days: list[int] = [3, 7, 14]
    require_approval_above_score: float = 0.9  # auto-send only for high-confidence messages


class Settings(BaseSettings):
    env: str = os.getenv("ENV", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    database: DatabaseSettings = DatabaseSettings()
    redis: RedisSettings = RedisSettings()
    vector_db: VectorDBSettings = VectorDBSettings()
    anthropic: AnthropicSettings = AnthropicSettings()
    hubspot: HubSpotSettings = HubSpotSettings()
    smartlead: SmartleadSettings = SmartleadSettings()
    apify: ApifySettings = ApifySettings()
    linkedin: LinkedInSettings = LinkedInSettings()
    slack: SlackSettings = SlackSettings()
    experiments: ExperimentSettings = ExperimentSettings()
    outbound: OutboundSettings = OutboundSettings()

    # ICP definition – override via env or config file
    icp_industries: list[str] = [
        "cybersecurity",
        "fintech",
        "saas",
        "devtools",
        "healthcare-tech",
    ]
    icp_employee_ranges: list[str] = ["50-200", "201-500", "501-1000"]
    icp_geographies: list[str] = ["US", "UK", "CA", "AU", "DE"]
    icp_titles: list[str] = [
        "CISO",
        "VP of Security",
        "Head of Security",
        "VP Engineering",
        "CTO",
        "CEO",
    ]

    class Config:
        env_file = ".env"
        env_nested_delimiter = "__"


settings = Settings()
