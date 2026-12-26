from collections.abc import Iterator

import pytest

from chainlog_search_api.config import Settings
from chainlog_search_api.storage import EventStore


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        CHAINLOG_URL="http://chainlog.test",
        SQLITE_PATH=tmp_path / "events.sqlite3",
        SYNC_INTERVAL_SECONDS=5,
        SYNC_MAX_PAGES=3,
        SYNC_PAGE_LIMIT=2,
    )


@pytest.fixture
def store(settings: Settings) -> Iterator[EventStore]:
    yield EventStore(settings.sqlite_path)
