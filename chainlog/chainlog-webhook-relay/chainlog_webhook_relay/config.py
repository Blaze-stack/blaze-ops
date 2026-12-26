from functools import lru_cache
from typing import Optional

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    chainlog_url: AnyHttpUrl = Field(alias="CHAINLOG_URL")
    relay_secret: Optional[str] = Field(default=None, alias="RELAY_SECRET")
    github_webhook_secret: Optional[str] = Field(default=None, alias="GITHUB_WEBHOOK_SECRET")
    chainlog_timeout_seconds: float = Field(default=5.0, alias="CHAINLOG_TIMEOUT_SECONDS")
    chainlog_retries: int = Field(default=1, alias="CHAINLOG_RETRIES")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
