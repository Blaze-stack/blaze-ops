from functools import lru_cache
from pathlib import Path

from pydantic import AnyHttpUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    chainlog_url: AnyHttpUrl = Field("http://localhost:8080", alias="CHAINLOG_URL")
    sqlite_path: Path = Field(Path("./data/chainlog-search.sqlite3"), alias="SQLITE_PATH")
    sync_interval_seconds: int = Field(60, ge=5, alias="SYNC_INTERVAL_SECONDS")
    sync_max_pages: int = Field(10, ge=1, le=100, alias="SYNC_MAX_PAGES")
    sync_page_limit: int = Field(100, ge=1, le=1000, alias="SYNC_PAGE_LIMIT")
    http_timeout_seconds: float = Field(10.0, gt=0, le=60, alias="HTTP_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    @field_validator("chainlog_url")
    @classmethod
    def trim_chainlog_url(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        return value

    @property
    def chainlog_url_text(self) -> str:
        return str(self.chainlog_url).rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
