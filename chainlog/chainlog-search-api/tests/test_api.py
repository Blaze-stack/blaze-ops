import pytest
import respx
from fastapi.testclient import TestClient
from httpx import Response

from chainlog_search_api.api import create_app, get_settings, get_store
from chainlog_search_api.models import normalize_event


@pytest.fixture
def client(settings, store):
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_store] = lambda: store
    return TestClient(app)


def test_health_and_events(client, store):
    store.upsert_events(
        [
            normalize_event(
                {
                    "sequence": 1,
                    "hash": "h1",
                    "timestamp": "2026-06-18T01:00:00Z",
                    "kind": "deploy",
                    "message": "API ready",
                }
            )
        ]
    )

    health = client.get("/health")
    events = client.get("/events")

    assert health.status_code == 200
    assert health.json()["events"] == 1
    assert events.status_code == 200
    assert events.json()[0]["hash"] == "h1"


def test_search_timeline_and_export(client, store):
    store.upsert_events(
        [
            normalize_event(
                {
                    "sequence": 1,
                    "hash": "h1",
                    "timestamp": "2026-06-18T01:00:00Z",
                    "kind": "deploy",
                    "message": "Searchable event",
                }
            )
        ]
    )

    assert client.get("/search", params={"q": "Searchable"}).json()[0]["hash"] == "h1"
    assert client.get("/timeline").json() == [{"day": "2026-06-18", "kind": "deploy", "count": 1}]
    assert '"hash": "h1"' in client.get("/export.jsonl").text


@pytest.mark.asyncio
@respx.mock
async def test_sync_endpoint(client):
    respx.get("http://chainlog.test/events").mock(
        return_value=Response(
            200,
            json={
                "events": [
                    {
                        "sequence": 1,
                        "hash": "abc",
                        "timestamp": "2026-06-18T01:00:00Z",
                        "kind": "deploy",
                        "message": "Synced via API",
                    }
                ]
            },
        )
    )

    response = client.post("/sync")

    assert response.status_code == 200
    assert response.json()["inserted"] == 1
