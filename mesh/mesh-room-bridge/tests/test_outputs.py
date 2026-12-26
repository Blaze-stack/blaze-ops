from mesh_room_bridge.http import HttpResponse
from mesh_room_bridge.outputs import DiscordWebhookOutput, JsonlOutput, neutralize_mentions


class FakeTransport:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return HttpResponse(204, None)


def test_jsonl_output_writes_event(tmp_path):
    output = JsonlOutput(tmp_path / "events.jsonl")

    output.publish({"id": "e1", "summary": "safe"})

    assert '"id": "e1"' in (tmp_path / "events.jsonl").read_text(encoding="utf-8")


def test_discord_output_neutralizes_mentions(monkeypatch):
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.example.invalid/webhook")
    transport = FakeTransport()
    output = DiscordWebhookOutput(webhook_url_env="DISCORD_WEBHOOK_URL", transport=transport)

    output.publish({"summary": "hello @everyone"})

    method, url, kwargs = transport.calls[0]
    assert method == "POST"
    assert url == "https://discord.example.invalid/webhook"
    assert kwargs["json_body"]["content"] == neutralize_mentions("hello @everyone")
    assert kwargs["json_body"]["allowed_mentions"] == {"parse": []}

