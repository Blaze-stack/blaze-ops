"""Repository audit orchestration."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .config import Defaults, RepoTarget
from .github import ApiResponse, GitHubApiError, GitHubClient
from .metrics import RepoMetrics, normalize_repo_metrics


def audit_repo(
    client: GitHubClient,
    target: RepoTarget,
    defaults: Defaults,
    *,
    now: datetime | None = None,
) -> RepoMetrics:
    observed_at = now or datetime.now(timezone.utc)
    stale_branch_limit = target.max_branches or defaults.max_branches
    max_commits = target.max_commits or defaults.max_commits
    max_workflow_runs = target.max_workflow_runs or defaults.max_workflow_runs
    unavailable: list[str] = []

    repo = _safe("repo", unavailable, lambda: client.get_repo(target.owner, target.name).data) or {}
    default_branch = repo.get("default_branch") if isinstance(repo, dict) else None
    since = (observed_at - timedelta(days=defaults.recent_commit_days)).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    issues = _safe("issues", unavailable, lambda: client.list_open_issues(target.owner, target.name).data) or []
    pulls = _safe("pulls", unavailable, lambda: client.list_open_pulls(target.owner, target.name).data) or []
    commits = (
        _safe(
            "commits",
            unavailable,
            lambda: client.list_recent_commits(
                target.owner,
                target.name,
                branch=default_branch,
                since=since,
                per_page=max_commits,
            ).data,
        )
        or []
    )
    branches = _branches_with_dates(client, target, unavailable, max_branches=stale_branch_limit)
    workflow_runs = _safe(
        "workflow_runs",
        unavailable,
        lambda: client.list_workflow_runs(target.owner, target.name, per_page=max_workflow_runs).data,
    )

    raw = {
        "repo": repo,
        "issues": issues,
        "pulls": pulls,
        "commits": commits,
        "branches": branches,
        "workflow_runs": workflow_runs,
        "unavailable": unavailable,
    }
    return normalize_repo_metrics(target, raw, defaults, observed_at)


def _branches_with_dates(
    client: GitHubClient,
    target: RepoTarget,
    unavailable: list[str],
    *,
    max_branches: int,
) -> list[dict[str, Any]]:
    branches = _safe(
        "branches",
        unavailable,
        lambda: client.list_branches(target.owner, target.name, per_page=max_branches).data,
    )
    if not isinstance(branches, list):
        return []
    enriched: list[dict[str, Any]] = []
    for branch in branches[:max_branches]:
        if not isinstance(branch, dict):
            continue
        copy = dict(branch)
        commit = copy.get("commit") if isinstance(copy.get("commit"), dict) else {}
        sha = commit.get("sha")
        if isinstance(sha, str) and sha:
            details = _safe(
                f"branch_commit:{copy.get('name', sha)}",
                unavailable,
                lambda sha=sha: client.get_commit(target.owner, target.name, sha).data,
            )
            if details:
                copy["commit"] = {**commit, "details": details}
        enriched.append(copy)
    return enriched


def _safe(label: str, unavailable: list[str], callback: Callable[[], Any]) -> Any:
    try:
        result = callback()
    except (GitHubApiError, OSError, ValueError):
        unavailable.append(label)
        return None
    if isinstance(result, ApiResponse):
        return result.data
    return result
