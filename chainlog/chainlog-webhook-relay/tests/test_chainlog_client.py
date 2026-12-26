import httpx
import pytest

from chainlog_webhook_relay.chainlog_client import ChainlogClient, ChainlogClientError


@pytest.mark.asyncio
async def test_chainlog_client_posts_event(monkeypatch) -> None:
    requests = []
    original_async_client = httpx.AsyncClient

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(201, json={"id": "evt_1"})

    transport = httpx.MockTransport(handler)

    class MockAsyncClient:
        def __init__(self, timeout: float) -> None:
            self._client = original_async_client(transport=transport, timeout=timeout)

        async def __aenter__(self):
            return self._client

        async def __aexit__(self, exc_type, exc, tb):
            await self._client.aclose()

    monkeypatch.setattr(httpx, "AsyncClient", MockAsyncClient)

    client = ChainlogClient("https://chainlog.test", timeout_seconds=1, retries=0)
    result = await client.append_event({"source": "test"})

    assert result == {"id": "evt_1"}
    assert requests[0].url == "https://chainlog.test/events"


@pytest.mark.asyncio
async def test_chainlog_client_retries_then_fails(monkeypatch) -> None:
    attempts = 0
    original_async_client = httpx.AsyncClient

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503, json={"error": "down"})

    transport = httpx.MockTransport(handler)

    class MockAsyncClient:
        def __init__(self, timeout: float) -> None:
            self._client = original_async_client(transport=transport, timeout=timeout)

        async def __aenter__(self):
            return self._client

        async def __aexit__(self, exc_type, exc, tb):
            await self._client.aclose()

    monkeypatch.setattr(httpx, "AsyncClient", MockAsyncClient)

    client = ChainlogClient("https://chainlog.test", timeout_seconds=1, retries=1)

    with pytest.raises(ChainlogClientError):
        await client.append_event({"source": "test"})
    assert attempts == 2
