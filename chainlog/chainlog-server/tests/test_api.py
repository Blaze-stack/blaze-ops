from fastapi.testclient import TestClient

from chainlog_server.main import create_app


def test_event_lifecycle(tmp_path):
    app = create_app(tmp_path / "chainlog.sqlite3")
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    first = client.post(
        "/events",
        json={
            "kind": "deployment",
            "message": "Published the first server build",
            "actor": "release-bot",
            "metadata": {"commit": "abc123", "environment": "test"},
        },
    )
    assert first.status_code == 201
    first_body = first.json()
    assert first_body["sequence"] == 1
    assert first_body["previous_hash"] is None
    assert len(first_body["hash"]) == 64

    second = client.post(
        "/events",
        json={
            "kind": "notice",
            "message": "Public verification endpoint is online",
            "metadata": {"visible": True},
        },
    )
    assert second.status_code == 201
    second_body = second.json()
    assert second_body["sequence"] == 2
    assert second_body["previous_hash"] == first_body["hash"]

    events = client.get("/events?limit=10")
    assert events.status_code == 200
    events_body = events.json()
    assert events_body["count"] == 2
    assert [event["sequence"] for event in events_body["events"]] == [2, 1]

    verify = client.get("/verify")
    assert verify.status_code == 200
    assert verify.json() == {
        "ok": True,
        "event_count": 2,
        "broken_sequence": None,
        "reason": None,
        "head_hash": second_body["hash"],
    }


def test_event_validation_rejects_missing_required_fields(tmp_path):
    app = create_app(tmp_path / "chainlog.sqlite3")
    client = TestClient(app)

    response = client.post("/events", json={"message": "missing kind"})

    assert response.status_code == 422


def test_event_validation_rejects_extra_fields(tmp_path):
    app = create_app(tmp_path / "chainlog.sqlite3")
    client = TestClient(app)

    response = client.post(
        "/events",
        json={
            "kind": "deployment",
            "message": "Published",
            "unexpected": "not accepted",
        },
    )

    assert response.status_code == 422
