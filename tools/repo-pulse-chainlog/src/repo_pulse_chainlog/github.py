"""Small read-only GitHub REST client."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib import error, parse, request


Transport = Callable[[str, Mapping[str, str], float], tuple[int, Mapping[str, str], bytes]]


@dataclass(frozen=True)
class ApiResponse:
    data: Any
    headers: Mapping[str, str]
    status: int


class GitHubApiError(RuntimeError):
    """Raised when GitHub returns a non-success status."""

    def __init__(self, status: int, message: str, resource: str):
        super().__init__(f"GitHub API returned {status} for {resource}: {message}")
        self.status = status
        self.message = message
        self.resource = resource


def _default_transport(url: str, headers: Mapping[str, str], timeout: float) -> tuple[int, Mapping[str, str], bytes]:
    req = request.Request(url, headers=dict(headers), method="GET")
    try:
        with request.urlopen(req, timeout=timeout) as response:
            return response.status, dict(response.headers), response.read()
    except error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


class GitHubClient:
    """Read-only GitHub REST client with injectable transport for tests."""

    def __init__(
        self,
        *,
        token: str | None = None,
        base_url: str = "https://api.github.com",
        timeout_seconds: float = 20,
        transport: Transport | None = None,
    ) -> None:
        self._token = token
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._transport = transport or _default_transport

    def get_repo(self, owner: str, repo: str) -> ApiResponse:
        return self._get(f"/repos/{owner}/{repo}")

    def list_open_issues(self, owner: str, repo: str, *, per_page: int = 100) -> ApiResponse:
        return self._get(
            f"/repos/{owner}/{repo}/issues",
            {"state": "open", "per_page": str(per_page)},
        )

    def list_open_pulls(self, owner: str, repo: str, *, per_page: int = 100) -> ApiResponse:
        return self._get(
            f"/repos/{owner}/{repo}/pulls",
            {"state": "open", "per_page": str(per_page)},
        )

    def list_recent_commits(
        self,
        owner: str,
        repo: str,
        *,
        branch: str | None = None,
        since: str | None = None,
        per_page: int = 30,
    ) -> ApiResponse:
        params = {"per_page": str(per_page)}
        if branch:
            params["sha"] = branch
        if since:
            params["since"] = since
        return self._get(f"/repos/{owner}/{repo}/commits", params)

    def list_branches(self, owner: str, repo: str, *, per_page: int = 100) -> ApiResponse:
        return self._get(f"/repos/{owner}/{repo}/branches", {"per_page": str(per_page)})

    def get_commit(self, owner: str, repo: str, ref: str) -> ApiResponse:
        return self._get(f"/repos/{owner}/{repo}/commits/{parse.quote(ref, safe='')}")

    def list_workflow_runs(self, owner: str, repo: str, *, per_page: int = 10) -> ApiResponse:
        return self._get(f"/repos/{owner}/{repo}/actions/runs", {"per_page": str(per_page)})

    def _get(self, path: str, params: Mapping[str, str] | None = None) -> ApiResponse:
        query = f"?{parse.urlencode(params)}" if params else ""
        url = f"{self._base_url}{path}{query}"
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "repo-pulse-chainlog/0.1.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        status, response_headers, body = self._transport(url, headers, self._timeout_seconds)
        data = _decode_json(body)
        if status >= 400:
            message = _error_message(data)
            raise GitHubApiError(status, message, path)
        return ApiResponse(data=data, headers=response_headers, status=status)


def _decode_json(body: bytes) -> Any:
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _error_message(data: Any) -> str:
    if isinstance(data, dict) and isinstance(data.get("message"), str):
        return data["message"]
    return "request failed"
