from chainlog_webhook_relay.normalizers import normalize_generic_event, normalize_github_event


def test_generic_normalization_preserves_payload() -> None:
    payload = {"event_type": "deploy", "action": "completed", "service": "api"}
    event = normalize_generic_event(payload)

    assert event["source"] == "generic"
    assert event["event_type"] == "deploy"
    assert event["action"] == "completed"
    assert event["summary"] == "generic deploy:completed"
    assert event["payload"] == payload


def test_github_normalization_extracts_repo_action_sender_metadata() -> None:
    payload = {
        "action": "opened",
        "repository": {
            "id": 123,
            "name": "chainlog",
            "full_name": "acme/chainlog",
            "html_url": "https://github.com/acme/chainlog",
            "default_branch": "main",
            "private": False,
        },
        "sender": {
            "id": 456,
            "login": "octocat",
            "html_url": "https://github.com/octocat",
            "type": "User",
        },
    }

    event = normalize_github_event(payload, "pull_request", "delivery-1")

    assert event["source"] == "github"
    assert event["event_type"] == "pull_request"
    assert event["action"] == "opened"
    assert event["metadata"]["delivery_id"] == "delivery-1"
    assert event["metadata"]["repository"]["full_name"] == "acme/chainlog"
    assert event["metadata"]["sender"]["login"] == "octocat"
