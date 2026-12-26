import pytest
import respx
from httpx import Response

from chainlog_search_api.sync import ChainlogClient, sync_once


@pytest.mark.asyncio
@respx.mock
async def test_chainlog_client_fetches_paginated_events(settings):
    respx.get("http://chainlog.test/events").mock(
        side_effect=[
            Response(200, json={"events": [{"sequence": 1, "hash": "a"}, {"sequence": 2, "hash": "b"}]}),
            Response(200, json={"events": [{"sequence": 3, "hash": "c"}]}),
        ]
    )

    events = await ChainlogClient(settings).fetch_events()

    assert [event["hash"] for event in events] == ["a", "b", "c"]


@pytest.mark.asyncio
@respx.mock
async def test_sync_once_normalizes_and_stores_events(settings, store):
    respx.get("http://chainlog.test/events").mock(
        return_value=Response(
            200,
            json={
                "events": [
                    {
                        "sequence": 1,
                        "hash": "abc",
                        "timestamp": "2026-06-18T01:00:00Z",
                        "kind": "deploy",
                        "message": "Indexed event",
                    }
                ]
            },
        )
    )

    result = await sync_once(settings, store)

    assert result.fetched == 1
    assert result.inserted == 1
    assert result.updated == 0
    assert store.count() == 1
