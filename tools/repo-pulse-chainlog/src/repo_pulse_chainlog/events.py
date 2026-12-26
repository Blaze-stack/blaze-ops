"""Public-safe repo.pulse event construction."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .metrics import RepoMetrics


EVENT_TYPE = "repo.pulse"
EVENT_VERSION = "1.0"


def build_repo_pulse_event(metrics: RepoMetrics) -> dict[str, Any]:
    payload = {
        "type": EVENT_TYPE,
        "version": EVENT_VERSION,
        "id": _event_id(metrics),
        "source": "repo-pulse-chainlog",
        "observed_at": metrics.observed_at,
        "repo": {
            "owner": metrics.owner,
            "name": metrics.name,
            "full_name": metrics.full_name,
            "html_url": metrics.html_url,
            "default_branch": metrics.default_branch,
        },
        "summary": {
            "risk": metrics.risk,
            "open_issues": metrics.open_issues,
            "open_pull_requests": metrics.open_pull_requests,
            "recent_commits": metrics.recent_commits,
            "stale_branches": len(metrics.stale_branches),
            "workflow_available": metrics.workflow.available,
            "workflow_status": metrics.workflow.status,
            "workflow_conclusion": metrics.workflow.conclusion,
        },
        "signals": list(metrics.signals),
        "unavailable": list(metrics.unavailable),
        "links": _links(metrics),
    }
    return _without_none(payload)


def assert_public_safe_event(event: dict[str, Any]) -> None:
    serialized = json.dumps(event, sort_keys=True).lower()
    forbidden = ("token", "authorization", "webhook", "secret", "password")
    for word in forbidden:
        if word in serialized:
            raise ValueError(f"Event contains forbidden public-safety word: {word}")


def _event_id(metrics: RepoMetrics) -> str:
    basis = f"{EVENT_TYPE}|{metrics.full_name}|{metrics.observed_at}"
    digest = hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]
    safe_name = metrics.full_name.replace("/", ".").lower()
    return f"{EVENT_TYPE}.{safe_name}.{digest}"


def _links(metrics: RepoMetrics) -> dict[str, str]:
    if not metrics.html_url:
        return {}
    base = metrics.html_url.rstrip("/")
    return {
        "github": base,
        "issues": f"{base}/issues",
        "pull_requests": f"{base}/pulls",
        "actions": f"{base}/actions",
    }


def _without_none(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _without_none(item) for key, item in value.items() if item is not None}
    if isinstance(value, list):
        return [_without_none(item) for item in value if item is not None]
    return value
