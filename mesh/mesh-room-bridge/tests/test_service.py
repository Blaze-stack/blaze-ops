import json

from mesh_room_bridge.clients import ChainlogClient, MeshRelayClient
from mesh_room_bridge.config import load_config
from mesh_room_bridge.http import HttpResponse
from mesh_room_bridge.outputs import JsonlOutput
from mesh_room_bridge.redaction import Redactor
from mesh_room_bridge.service import BridgeService
from mesh_room_bridge.store import DedupeStore


class RoutingTransport:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        if method == "GET" and "/rooms/ops/messages" in url:
            return HttpResponse(200, {"messages": [{"id": "m1", "text": "safe"}]})
        if method == "POST" and "/events" in url:
            return HttpResponse(202, {"ok": True})
        return HttpResponse(200, {"events": []})


def test_service_once_publishes_and_dedupes(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "mesh": {
                    "base_url": "https://mesh.example.invalid/api",
                    "rooms": [{"id": "ops", "direction": "mesh_to_chainlog"}],
                },
                "chainlog": {
                    "enabled": True,
                    "base_url": "https://chainlog.example.invalid/api",
                },
                "outputs": {
                    "sqlite_path": str(tmp_path / "history.sqlite3"),
                    "jsonl_path": str(tmp_path / "events.jsonl"),
                    "write_jsonl": True,
                    "publish_chainlog": True,
                },
            }
        ),
        encoding="utf-8",
    )
    config = load_config(config_path)
    transport = RoutingTransport()
    service = BridgeService(
        config=config,
        mesh_client=MeshRelayClient(config.mesh.base_url, transport=transport),
        chainlog_client=ChainlogClient(config.chainlog.base_url, transport=transport),
        store=DedupeStore(config.outputs.sqlite_path),
        redactor=Redactor(config.redaction),
        jsonl_output=JsonlOutput(config.outputs.jsonl_path),
    )

    first = service.run_once()
    second = service.run_once()

    assert first.mesh_messages_published == 1
    assert second.mesh_messages_deduped == 1
    assert (tmp_path / "events.jsonl").read_text(encoding="utf-8").count("\n") == 1

