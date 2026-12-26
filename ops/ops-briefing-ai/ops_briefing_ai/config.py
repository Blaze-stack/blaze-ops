from functools import lru_cache
from typing import Optional

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_api_url: Optional[HttpUrl] = Field(default=None, alias="LLM_API_URL")
    llm_api_key: Optional[str] = Field(default=None, alias="LLM_API_KEY")
    llm_model: Optional[str] = Field(default=None, alias="LLM_MODEL")
    chainlog_events_url: Optional[HttpUrl] = Field(default=None, alias="CHAINLOG_EVENTS_URL")
    chainlog_post_url: Optional[HttpUrl] = Field(default=None, alias="CHAINLOG_POST_URL")
    chainlog_api_key: Optional[str] = Field(default=None, alias="CHAINLOG_API_KEY")
    public_ops_status_url: Optional[HttpUrl] = Field(default=None, alias="PUBLIC_OPS_STATUS_URL")
    edgepower_events_url: Optional[HttpUrl] = Field(default=None, alias="EDGEPOWER_EVENTS_URL")
    discord_webhook_url: Optional[HttpUrl] = Field(default=None, alias="DISCORD_WEBHOOK_URL")
    request_timeout_seconds: float = Field(default=10.0, alias="REQUEST_TIMEOUT_SECONDS")


@lru_cache
def get_settings() -> Settings:
    return Settings()
