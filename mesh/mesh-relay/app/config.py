from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "mesh-relay"
    database_url: str = "sqlite:///./mesh-relay.db"
    post_shared_secret: Optional[str] = None

    model_config = SettingsConfigDict(env_prefix="MESH_RELAY_", env_file=".env")

    @property
    def sqlite_path(self) -> Path:
        if not self.database_url.startswith("sqlite:///"):
            raise ValueError("Only sqlite:/// database URLs are supported.")
        return Path(self.database_url.removeprefix("sqlite:///"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
