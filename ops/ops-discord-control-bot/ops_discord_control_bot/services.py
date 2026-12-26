from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


def _join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


@dataclass(frozen=True)
class ServiceResult:
    service: str
    configured: bool
    ok: bool
    status_code: int | None = None
    data: Any = None
    error: str | None = None


class OpsServiceClient:
    def __init__(
        self,
        *,
        chainlog_url: str | None = None,
        edgepower_url: str | None = None,
        public_status_url: str | None = None,
        mesh_relay_url: str | None = None,
        timeout: float = 8.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.chainlog_url = chainlog_url
        self.edgepower_url = edgepower_url
        self.public_status_url = public_status_url
        self.mesh_relay_url = mesh_relay_url
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _request_json(
        self,
        service: str,
        base_url: str | None,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> ServiceResult:
        if not base_url:
            return ServiceResult(service=service, configured=False, ok=False)

        try:
            response = await self._client.request(
                method, _join_url(base_url, path), **kwargs
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            return ServiceResult(
                service=service,
                configured=True,
                ok=False,
                status_code=exc.response.status_code,
                error=exc.response.text[:300],
            )
        except httpx.HTTPError as exc:
            return ServiceResult(
                service=service, configured=True, ok=False, error=str(exc)
            )

        try:
            data = response.json()
        except ValueError:
            data = response.text
        return ServiceResult(
            service=service,
            configured=True,
            ok=True,
            status_code=response.status_code,
            data=data,
        )

    async def check_health(self) -> list[ServiceResult]:
        return [
            await self._request_json("chainlog", self.chainlog_url, "GET", "/health"),
            await self._request_json(
                "edgepower", self.edgepower_url, "GET", "/health"
            ),
            await self._request_json(
                "public_ops_status", self.public_status_url, "GET", "/health"
            ),
            await self._request_json("mesh_relay", self.mesh_relay_url, "GET", "/health"),
        ]

    async def chainlog_recent(self, limit: int = 10) -> ServiceResult:
        return await self._request_json(
            "chainlog", self.chainlog_url, "GET", "/events", params={"limit": limit}
        )

    async def create_edgepower_job(
        self, kind: str, payload: dict[str, Any]
    ) -> ServiceResult:
        return await self._request_json(
            "edgepower",
            self.edgepower_url,
            "POST",
            "/jobs",
            json={"kind": kind, "payload": payload},
        )

    async def public_status(self) -> ServiceResult:
        return await self._request_json(
            "public_ops_status", self.public_status_url, "GET", "/api/status"
        )

    async def mesh_post(self, room: str, message: str) -> ServiceResult:
        return await self._request_json(
            "mesh_relay",
            self.mesh_relay_url,
            "POST",
            f"/rooms/{room}/messages",
            json={"sender": "ops-discord-control-bot", "content": message},
        )
