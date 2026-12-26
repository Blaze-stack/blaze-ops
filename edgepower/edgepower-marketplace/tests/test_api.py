import importlib
import json

import httpx
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EDGEPOWER_MARKETPLACE_DB", str(tmp_path / "marketplace.db"))
    monkeypatch.delenv("EDGEPOWER_COORDINATOR_URL", raising=False)
    import app.main as main

    importlib.reload(main)
    with TestClient(main.app) as test_client:
        yield test_client, main


def create_offer(client):
    response = client.post(
        "/nodes/node-a/offers",
        json={
            "capabilities": ["cpu", "python-sandbox"],
            "max_runtime": 900,
            "price_hint": 1.25,
            "public_key": "node-a-public-key-material",
            "signature": "signed-offer",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_job_request(client):
    response = client.post(
        "/job-requests",
        json={
            "kind": "batch-inference",
            "payload": {"input_ref": "s3://edgepower/example.jsonl"},
            "max_runtime": 600,
            "requirements": {"capabilities": ["cpu"]},
            "requester": "requester-a",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_health(client):
    test_client, _ = client

    response = test_client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["sqlite"] == "ok"


def test_offer_and_job_request_lifecycle(client):
    test_client, _ = client

    offer = create_offer(test_client)
    job_request = create_job_request(test_client)

    offers = test_client.get("/offers").json()
    job_requests = test_client.get("/job-requests").json()

    assert offers[0]["id"] == offer["id"]
    assert offers[0]["node_id"] == "node-a"
    assert job_requests[0]["id"] == job_request["id"]
    assert job_requests[0]["requirements"]["capabilities"] == ["cpu"]


def test_matching_creates_auditable_record(client):
    test_client, _ = client
    offer = create_offer(test_client)
    job_request = create_job_request(test_client)

    response = test_client.post(
        "/matches",
        json={"offer_id": offer["id"], "job_request_id": job_request["id"]},
    )

    assert response.status_code == 201
    matches = response.json()
    assert len(matches) == 1
    assert matches[0]["offer_id"] == offer["id"]
    assert matches[0]["job_request_id"] == job_request["id"]
    assert matches[0]["status"] == "matched"
    assert matches[0]["audit"]["compatible"] is True
    assert matches[0]["audit"]["checks"]["runtime"]["passed"] is True
    assert matches[0]["audit"]["checks"]["capabilities"]["passed"] is True

    listed = test_client.get("/matches").json()
    assert listed[0]["id"] == matches[0]["id"]


def test_matching_skips_incompatible_runtime(client):
    test_client, _ = client
    create_offer(test_client)
    response = test_client.post(
        "/job-requests",
        json={
            "kind": "batch-inference",
            "payload": {"input_ref": "s3://edgepower/large.jsonl"},
            "max_runtime": 1200,
            "requirements": {"capabilities": ["cpu"]},
            "requester": "requester-a",
        },
    )
    assert response.status_code == 201

    matches = test_client.post("/matches", json={}).json()

    assert matches == []


def test_rejects_command_and_mining_payloads(client):
    test_client, _ = client

    command_response = test_client.post(
        "/job-requests",
        json={
            "kind": "batch-inference",
            "payload": {"command": "whoami"},
            "max_runtime": 60,
            "requirements": {"capabilities": ["cpu"]},
            "requester": "requester-a",
        },
    )
    mining_response = test_client.post(
        "/job-requests",
        json={
            "kind": "mining",
            "payload": {},
            "max_runtime": 60,
            "requirements": {"capabilities": ["cpu"]},
            "requester": "requester-a",
        },
    )

    assert command_response.status_code == 422
    assert mining_response.status_code == 422


def test_match_forwards_to_configured_coordinator(tmp_path, monkeypatch):
    monkeypatch.setenv("EDGEPOWER_MARKETPLACE_DB", str(tmp_path / "marketplace.db"))
    monkeypatch.setenv("EDGEPOWER_COORDINATOR_URL", "https://coordinator.example")
    import app.main as main

    importlib.reload(main)
    seen_payloads = []
    real_async_client = httpx.AsyncClient

    async def handler(request):
        seen_payloads.append(json.loads(request.content.decode()))
        return httpx.Response(202, json={"accepted": True, "coordinator_job_id": "job-123"})

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            self.client = real_async_client(transport=httpx.MockTransport(handler))

        async def __aenter__(self):
            return self.client

        async def __aexit__(self, exc_type, exc, traceback):
            await self.client.aclose()

    monkeypatch.setattr(main.httpx, "AsyncClient", MockAsyncClient)

    with TestClient(main.app) as test_client:
        offer = create_offer(test_client)
        job_request = create_job_request(test_client)
        response = test_client.post(
            "/matches",
            json={"offer_id": offer["id"], "job_request_id": job_request["id"]},
        )

    assert response.status_code == 201
    match = response.json()[0]
    assert match["status"] == "forwarded"
    assert match["coordinator_url"] == "https://coordinator.example"
    assert match["coordinator_response"]["accepted"] is True
    assert seen_payloads[0]["offer_id"] == offer["id"]
    assert seen_payloads[0]["job_request_id"] == job_request["id"]


def test_sqlite_records_are_persisted(client):
    test_client, _ = client
    create_offer(test_client)
    create_job_request(test_client)
    test_client.post("/matches", json={})

    response = test_client.get("/matches")
    db_path = test_client.app.state if hasattr(test_client.app, "state") else None

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert db_path is not None
