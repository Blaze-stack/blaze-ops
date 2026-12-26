import respx
from fastapi.testclient import TestClient
from httpx import Response

from ops_briefing_ai.service import app


def test_health():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@respx.mock
def test_create_json_briefing_from_mocked_feed():
    respx.get("https://chainlog.example.test/events").mock(
        return_value=Response(
            200,
            json={"events": [{"type": "incident", "title": "API outage", "severity": "critical"}]},
        )
    )
    client = TestClient(app)

    response = client.post(
        "/briefings",
        json={
            "chainlog_events_url": "https://chainlog.example.test/events",
            "output_format": "json",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["incidents"][0]["title"] == "API outage"
    assert body["_outputs"] == {"chainlog_posted": False, "discord_sent": False}

