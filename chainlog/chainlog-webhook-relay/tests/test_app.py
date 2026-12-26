import hashlib
import hmac

from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "chainlog_configured": True}


def test_generic_webhook_requires_relay_secret_when_configured(configured_client, mock_chainlog) -> None:
    client = configured_client(RELAY_SECRET="relay-secret")

    missing = client.post("/webhooks/generic", json={"event_type": "build"})
    assert missing.status_code == 401
    assert mock_chainlog.events == []

    accepted = client.post(
        "/webhooks/generic",
        headers={"X-Relay-Secret": "relay-secret"},
        json={"event_type": "build", "action": "passed"},
    )
    assert accepted.status_code == 202
    assert mock_chainlog.events[0]["event_type"] == "build"


def test_github_webhook_verifies_signature_when_configured(configured_client, mock_chainlog) -> None:
    client = configured_client(GITHUB_WEBHOOK_SECRET="github-secret")
    body = b'{"action":"created","repository":{"full_name":"acme/repo"},"sender":{"login":"octocat"}}'
    signature = "sha256=" + hmac.new(b"github-secret", body, hashlib.sha256).hexdigest()

    bad = client.post(
        "/webhooks/github",
        headers={"X-GitHub-Event": "issues", "X-Hub-Signature-256": "sha256=bad"},
        content=body,
    )
    assert bad.status_code == 401
    assert mock_chainlog.events == []

    accepted = client.post(
        "/webhooks/github",
        headers={
            "Content-Type": "application/json",
            "X-GitHub-Event": "issues",
            "X-GitHub-Delivery": "delivery-123",
            "X-Hub-Signature-256": signature,
        },
        content=body,
    )
    assert accepted.status_code == 202
    assert mock_chainlog.events[0]["source"] == "github"
    assert mock_chainlog.events[0]["metadata"]["repository"]["full_name"] == "acme/repo"


def test_github_webhook_accepts_unsigned_when_secret_not_configured(client: TestClient, mock_chainlog) -> None:
    response = client.post(
        "/webhooks/github",
        headers={"X-GitHub-Event": "push"},
        json={"repository": {"full_name": "acme/repo"}, "sender": {"login": "octocat"}},
    )

    assert response.status_code == 202
    assert mock_chainlog.events[0]["event_type"] == "push"
