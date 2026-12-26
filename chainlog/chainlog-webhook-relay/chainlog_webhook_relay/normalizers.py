from typing import Any, Optional


JsonObject = dict[str, Any]


def normalize_generic_event(payload: JsonObject) -> JsonObject:
    event_type = _string_or_default(payload.get("event_type") or payload.get("type"), "generic")
    action = _optional_string(payload.get("action"))

    return {
        "source": "generic",
        "event_type": event_type,
        "action": action,
        "summary": _generic_summary(event_type, action),
        "metadata": {
            "relay": "chainlog-webhook-relay",
        },
        "payload": payload,
    }


def normalize_github_event(payload: JsonObject, event_name: Optional[str], delivery_id: Optional[str]) -> JsonObject:
    repository = payload.get("repository") if isinstance(payload.get("repository"), dict) else {}
    sender = payload.get("sender") if isinstance(payload.get("sender"), dict) else {}
    repo_full_name = _optional_string(repository.get("full_name"))
    action = _optional_string(payload.get("action"))
    normalized_event_name = _string_or_default(event_name, "github")

    return {
        "source": "github",
        "event_type": normalized_event_name,
        "action": action,
        "summary": _github_summary(normalized_event_name, action, repo_full_name),
        "metadata": {
            "delivery_id": delivery_id,
            "repository": {
                "id": repository.get("id"),
                "name": _optional_string(repository.get("name")),
                "full_name": repo_full_name,
                "html_url": _optional_string(repository.get("html_url")),
                "default_branch": _optional_string(repository.get("default_branch")),
                "private": repository.get("private"),
            },
            "sender": {
                "id": sender.get("id"),
                "login": _optional_string(sender.get("login")),
                "html_url": _optional_string(sender.get("html_url")),
                "type": _optional_string(sender.get("type")),
            },
        },
        "payload": payload,
    }


def _generic_summary(event_type: str, action: Optional[str]) -> str:
    if action:
        return f"generic {event_type}:{action}"
    return f"generic {event_type}"


def _github_summary(event_name: str, action: Optional[str], repo_full_name: Optional[str]) -> str:
    parts = ["github", event_name]
    if action:
        parts.append(action)
    if repo_full_name:
        parts.append(f"on {repo_full_name}")
    return " ".join(parts)


def _optional_string(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and value else None


def _string_or_default(value: Any, default: str) -> str:
    return value if isinstance(value, str) and value else default
