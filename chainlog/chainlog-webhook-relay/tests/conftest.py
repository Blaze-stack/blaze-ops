from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from chainlog_webhook_relay.config import Settings, get_settings
from chainlog_webhook_relay.main import app, get_chainlog_client


class MockChainlogClient:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []
        self.response = {"id": "evt_test"}

    async def append_event(self, event: dict[str, Any]) -> dict[str, Any]:
        self.events.append(event)
        return self.response


@pytest.fixture
def mock_chainlog() -> MockChainlogClient:
    return MockChainlogClient()


@pytest.fixture
def client(mock_chainlog: MockChainlogClient) -> Generator[TestClient, None, None]:
    settings = Settings(
        CHAINLOG_URL="https://chainlog.test",
        RELAY_SECRET=None,
        GITHUB_WEBHOOK_SECRET=None,
        CHAINLOG_TIMEOUT_SECONDS=1,
        CHAINLOG_RETRIES=0,
    )

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_chainlog_client] = lambda: mock_chainlog
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def configured_client(mock_chainlog: MockChainlogClient):
    def _make(**overrides: Any) -> TestClient:
        values = {
            "CHAINLOG_URL": "https://chainlog.test",
            "RELAY_SECRET": None,
            "GITHUB_WEBHOOK_SECRET": None,
            "CHAINLOG_TIMEOUT_SECONDS": 1,
            "CHAINLOG_RETRIES": 0,
        }
        values.update(overrides)
        settings = Settings(**values)

        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_chainlog_client] = lambda: mock_chainlog
        return TestClient(app)

    yield _make
    app.dependency_overrides.clear()
