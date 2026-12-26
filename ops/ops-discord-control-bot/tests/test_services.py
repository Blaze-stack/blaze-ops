import json
import asyncio

import httpx

from ops_discord_control_bot.services import OpsServiceClient


def _mock_client(handler):
    transport = httpx.MockTransport(handler)
    return httpx.AsyncClient(transport=transport)


def test_check_health_calls_configured_services() -> None:
    asyncio.run(_check_health_calls_configured_services())


async def _check_health_calls_configured_services() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url}")
        return httpx.Response(200, json={"status": "ok"})

    async with _mock_client(handler) as http_client:
        client = OpsServiceClient(
            chainlog_url="https://chainlog.test",
            edgepower_url="https://edge.test",
            public_status_url=None,
            mesh_relay_url="https://mesh.test",
            http_client=http_client,
        )
        results = await client.check_health()

    assert [result.service for result in results] == [
        "chainlog",
        "edgepower",
        "public_ops_status",
        "mesh_relay",
    ]
    assert results[2].configured is False
    assert all(result.ok for result in (results[0], results[1], results[3]))
    assert "GET https://chainlog.test/health" in seen
    assert "GET https://edge.test/health" in seen
    assert "GET https://mesh.test/health" in seen


def test_chainlog_recent_edgepower_status_and_mesh_calls() -> None:
    asyncio.run(_chainlog_recent_edgepower_status_and_mesh_calls())


async def _chainlog_recent_edgepower_status_and_mesh_calls() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.host == "chainlog.test":
            return httpx.Response(200, json=[{"event_type": "deploy"}])
        if request.url.host == "edge.test":
            return httpx.Response(201, json={"job_id": "job-1"})
        if request.url.host == "status.test":
            return httpx.Response(200, json={"ok": True})
        if request.url.host == "mesh.test":
            return httpx.Response(200, json={"sequence": 1})
        return httpx.Response(404)

    async with _mock_client(handler) as http_client:
        client = OpsServiceClient(
            chainlog_url="https://chainlog.test",
            edgepower_url="https://edge.test",
            public_status_url="https://status.test",
            mesh_relay_url="https://mesh.test",
            http_client=http_client,
        )

        recent = await client.chainlog_recent()
        job = await client.create_edgepower_job("echo", {"message": "hi"})
        status = await client.public_status()
        mesh = await client.mesh_post("general", "hello")

    assert recent.data == [{"event_type": "deploy"}]
    assert job.data == {"job_id": "job-1"}
    assert status.data == {"ok": True}
    assert mesh.data == {"sequence": 1}

    edge_request = next(req for req in requests if req.url.host == "edge.test")
    assert edge_request.method == "POST"
    assert edge_request.url.path == "/jobs"
    assert json.loads(edge_request.content) == {
        "kind": "echo",
        "payload": {"message": "hi"},
    }

    mesh_request = next(req for req in requests if req.url.host == "mesh.test")
    assert mesh_request.url.path == "/rooms/general/messages"
    assert json.loads(mesh_request.content) == {
        "sender": "ops-discord-control-bot",
        "content": "hello",
    }


def test_service_client_reports_http_errors() -> None:
    asyncio.run(_service_client_reports_http_errors())


async def _service_client_reports_http_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="down")

    async with _mock_client(handler) as http_client:
        client = OpsServiceClient(
            chainlog_url="https://chainlog.test", http_client=http_client
        )
        result = await client.chainlog_recent()

    assert result.configured is True
    assert result.ok is False
    assert result.status_code == 503
    assert result.error == "down"
