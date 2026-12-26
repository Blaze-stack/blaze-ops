import json

from mesh_room_bridge import cli
from mesh_room_bridge.service import ServiceStats


def write_config(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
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
                },
            }
        ),
        encoding="utf-8",
    )
    return path


class FakeService:
    def __init__(self, config):
        self.config = config

    def run_once(self):
        return ServiceStats(mesh_messages_seen=1, mesh_messages_published=1)

    def run_forever(self, *, interval_seconds=None, max_iterations=None):
        return ServiceStats(mesh_messages_seen=max_iterations or 1)


def test_cli_validate(tmp_path, capsys):
    config_path = write_config(tmp_path)

    assert cli.main(["--config", str(config_path), "validate"]) == 0

    assert "Config OK" in capsys.readouterr().out


def test_cli_once_uses_service(monkeypatch, tmp_path, capsys):
    config_path = write_config(tmp_path)
    monkeypatch.setattr(cli.BridgeService, "from_config", lambda config: FakeService(config))

    assert cli.main(["--config", str(config_path), "once"]) == 0

    assert "mesh_seen=1" in capsys.readouterr().out


def test_cli_export(tmp_path, capsys):
    config_path = write_config(tmp_path)

    assert cli.main(["--config", str(config_path), "export"]) == 0

    assert capsys.readouterr().out == ""

