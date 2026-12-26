from datetime import datetime, timezone

from repo_pulse_chainlog.config import Defaults, RepoTarget
from repo_pulse_chainlog.events import assert_public_safe_event, build_repo_pulse_event
from repo_pulse_chainlog.metrics import normalize_repo_metrics


def test_normalize_metrics_filters_pr_issues_and_flags_stale_branches():
    target = RepoTarget(owner="octo", name="repo")
    observed = datetime(2026, 6, 18, tzinfo=timezone.utc)
    raw = {
        "repo": {
            "full_name": "octo/repo",
            "html_url": "https://github.com/octo/repo",
            "default_branch": "main",
        },
        "issues": [{"number": 1}, {"number": 2, "pull_request": {"url": "x"}}],
        "pulls": [{"number": 2}],
        "commits": [{"sha": "new"}],
        "branches": [
            {
                "name": "main",
                "commit": {"sha": "sha-main", "details": {"commit": {"committer": {"date": "2026-06-17T00:00:00Z"}}}},
            },
            {
                "name": "old-topic",
                "commit": {"sha": "sha-old", "details": {"commit": {"committer": {"date": "2025-01-01T00:00:00Z"}}}},
            },
        ],
        "workflow_runs": {"workflow_runs": [{"name": "CI", "status": "completed", "conclusion": "success"}]},
        "unavailable": [],
    }

    metrics = normalize_repo_metrics(target, raw, Defaults(stale_branch_days=90), observed)

    assert metrics.open_issues == 1
    assert metrics.open_pull_requests == 1
    assert metrics.recent_commits == 1
    assert len(metrics.stale_branches) == 1
    assert metrics.stale_branches[0].name == "old-topic"
    assert metrics.workflow.conclusion == "success"
    assert metrics.risk == "low"


def test_event_payload_is_public_safe_repo_pulse():
    target = RepoTarget(owner="octo", name="repo")
    observed = datetime(2026, 6, 18, tzinfo=timezone.utc)
    metrics = normalize_repo_metrics(
        target,
        {
            "repo": {"full_name": "octo/repo", "html_url": "https://github.com/octo/repo", "default_branch": "main"},
            "issues": [],
            "pulls": [],
            "commits": [],
            "branches": [],
            "workflow_runs": None,
            "unavailable": ["workflow_runs"],
        },
        Defaults(),
        observed,
    )

    event = build_repo_pulse_event(metrics)
    assert_public_safe_event(event)

    assert event["type"] == "repo.pulse"
    assert event["repo"]["full_name"] == "octo/repo"
    assert event["summary"]["workflow_available"] is False
    serialized = str(event).lower()
    assert "token" not in serialized
    assert "webhook" not in serialized
