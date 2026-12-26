"""Repository metric normalization."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from .config import Defaults, RepoTarget


@dataclass(frozen=True)
class BranchMetric:
    name: str
    sha: str | None
    committed_at: str | None
    stale: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "sha": self.sha,
            "committed_at": self.committed_at,
            "stale": self.stale,
        }


@dataclass(frozen=True)
class WorkflowMetric:
    available: bool
    status: str | None = None
    conclusion: str | None = None
    name: str | None = None
    html_url: str | None = None
    updated_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "available": self.available,
            "status": self.status,
            "conclusion": self.conclusion,
            "name": self.name,
            "html_url": self.html_url,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class RepoMetrics:
    owner: str
    name: str
    full_name: str
    observed_at: str
    html_url: str | None
    default_branch: str | None
    open_issues: int
    open_pull_requests: int
    recent_commits: int
    stale_branches: tuple[BranchMetric, ...]
    workflow: WorkflowMetric
    risk: str
    signals: tuple[str, ...]
    unavailable: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "owner": self.owner,
            "name": self.name,
            "full_name": self.full_name,
            "observed_at": self.observed_at,
            "html_url": self.html_url,
            "default_branch": self.default_branch,
            "open_issues": self.open_issues,
            "open_pull_requests": self.open_pull_requests,
            "recent_commits": self.recent_commits,
            "stale_branches": [branch.to_dict() for branch in self.stale_branches],
            "stale_branch_count": len(self.stale_branches),
            "workflow": self.workflow.to_dict(),
            "risk": self.risk,
            "signals": list(self.signals),
            "unavailable": list(self.unavailable),
        }


def normalize_repo_metrics(
    target: RepoTarget,
    raw: dict[str, Any],
    defaults: Defaults,
    observed_at: datetime,
) -> RepoMetrics:
    repo = raw.get("repo") if isinstance(raw.get("repo"), dict) else {}
    unavailable = tuple(raw.get("unavailable", ()))
    default_branch = _str_or_none(repo.get("default_branch")) or "main"
    stale_after_days = target.stale_branch_days or defaults.stale_branch_days

    issues = [item for item in _list(raw.get("issues")) if "pull_request" not in item]
    pulls = _list(raw.get("pulls"))
    commits = _list(raw.get("commits"))
    stale_branches = _stale_branches(
        raw.get("branches", []),
        observed_at=observed_at,
        stale_after_days=stale_after_days,
        default_branch=default_branch,
    )
    workflow = _workflow_metric(raw.get("workflow_runs"))
    signals = _signals(
        open_issues=len(issues),
        open_pull_requests=len(pulls),
        recent_commits=len(commits),
        stale_branch_count=len(stale_branches),
        workflow=workflow,
        unavailable=unavailable,
    )
    risk = _risk_level(
        open_issues=len(issues),
        open_pull_requests=len(pulls),
        recent_commits=len(commits),
        stale_branch_count=len(stale_branches),
        workflow=workflow,
        unavailable_count=len(unavailable),
    )
    return RepoMetrics(
        owner=target.owner,
        name=target.name,
        full_name=_str_or_none(repo.get("full_name")) or target.full_name,
        observed_at=_iso_z(observed_at),
        html_url=_str_or_none(repo.get("html_url")),
        default_branch=default_branch,
        open_issues=len(issues),
        open_pull_requests=len(pulls),
        recent_commits=len(commits),
        stale_branches=tuple(stale_branches),
        workflow=workflow,
        risk=risk,
        signals=tuple(signals),
        unavailable=unavailable,
    )


def _stale_branches(
    branches: Any,
    *,
    observed_at: datetime,
    stale_after_days: int,
    default_branch: str,
) -> list[BranchMetric]:
    stale: list[BranchMetric] = []
    threshold = observed_at - timedelta(days=stale_after_days)
    for branch in _list(branches):
        name = _str_or_none(branch.get("name"))
        if not name or name == default_branch:
            continue
        committed_at = _branch_committed_at(branch)
        if not committed_at:
            continue
        parsed = _parse_datetime(committed_at)
        if parsed and parsed < threshold:
            commit = branch.get("commit") if isinstance(branch.get("commit"), dict) else {}
            stale.append(
                BranchMetric(
                    name=name,
                    sha=_str_or_none(commit.get("sha")),
                    committed_at=_iso_z(parsed),
                    stale=True,
                )
            )
    return stale


def _workflow_metric(raw_runs: Any) -> WorkflowMetric:
    if raw_runs is None:
        return WorkflowMetric(available=False)
    runs = raw_runs.get("workflow_runs") if isinstance(raw_runs, dict) else raw_runs
    run_list = _list(runs)
    if not run_list:
        return WorkflowMetric(available=True)
    latest = run_list[0]
    return WorkflowMetric(
        available=True,
        status=_str_or_none(latest.get("status")),
        conclusion=_str_or_none(latest.get("conclusion")),
        name=_str_or_none(latest.get("name")),
        html_url=_str_or_none(latest.get("html_url")),
        updated_at=_str_or_none(latest.get("updated_at")),
    )


def _signals(
    *,
    open_issues: int,
    open_pull_requests: int,
    recent_commits: int,
    stale_branch_count: int,
    workflow: WorkflowMetric,
    unavailable: tuple[str, ...],
) -> list[str]:
    signals: list[str] = []
    if workflow.available and workflow.conclusion in {"failure", "cancelled", "timed_out", "action_required"}:
        signals.append(f"latest workflow is {workflow.conclusion}")
    if open_pull_requests >= 10:
        signals.append(f"{open_pull_requests} open pull requests")
    if open_issues >= 50:
        signals.append(f"{open_issues} open issues")
    if stale_branch_count:
        signals.append(f"{stale_branch_count} stale branches")
    if recent_commits == 0:
        signals.append("no recent commits in configured window")
    if unavailable:
        signals.append(f"{len(unavailable)} signals unavailable")
    if not signals:
        signals.append("repo pulse looks healthy")
    return signals


def _risk_level(
    *,
    open_issues: int,
    open_pull_requests: int,
    recent_commits: int,
    stale_branch_count: int,
    workflow: WorkflowMetric,
    unavailable_count: int,
) -> str:
    score = 0
    if workflow.available and workflow.conclusion in {"failure", "timed_out", "action_required"}:
        score += 3
    elif workflow.available and workflow.conclusion in {"cancelled", "skipped"}:
        score += 1
    if open_pull_requests >= 20:
        score += 3
    elif open_pull_requests >= 10:
        score += 2
    elif open_pull_requests >= 5:
        score += 1
    if open_issues >= 100:
        score += 3
    elif open_issues >= 50:
        score += 2
    elif open_issues >= 20:
        score += 1
    if stale_branch_count >= 10:
        score += 3
    elif stale_branch_count >= 3:
        score += 2
    elif stale_branch_count >= 1:
        score += 1
    if recent_commits == 0:
        score += 1
    if unavailable_count >= 3:
        score += 1
    if score >= 5:
        return "high"
    if score >= 2:
        return "medium"
    return "low"


def _branch_committed_at(branch: dict[str, Any]) -> str | None:
    commit = branch.get("commit") if isinstance(branch.get("commit"), dict) else {}
    details = commit.get("details") if isinstance(commit.get("details"), dict) else {}
    commit_payload = details.get("commit") if isinstance(details.get("commit"), dict) else {}
    committer = commit_payload.get("committer") if isinstance(commit_payload.get("committer"), dict) else {}
    return _str_or_none(committer.get("date")) or _str_or_none(branch.get("committed_at"))


def _list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _parse_datetime(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _iso_z(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
