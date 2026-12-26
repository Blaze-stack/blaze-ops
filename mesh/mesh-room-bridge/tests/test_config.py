import json

import pytest

from mesh_room_bridge.config import ConfigError, load_config


def write_config(tmp_path, data):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def base_config():
    return {
        "mesh": {
            "base_url": "https://mesh.example.invalid/api",
            "token_env": "MESH_TOKEN",
            "rooms": [{"id": "ops", "direction": "mesh_to_chainlog"}],
        },
        "chainlog": {
            "enabled": True,
            "base_url": "https://chainlog.example.invalid/api",
            "token_env": "CHAINLOG_TOKEN",
        },
    }


def test_load_config_resolves_paths(tmp_path):
    path = write_config(tmp_path, base_config())

    config = load_config(path)

    assert config.mesh.base_url == "https://mesh.example.invalid/api"
    assert config.outputs.sqlite_path == (tmp_path / "data/history.sqlite3").resolve()
    assert config.mesh.rooms[0].mesh_to_chainlog_enabled


def test_rejects_inline_secret(tmp_path):
    data = base_config()
    data["mesh"]["token"] = "do-not-put-this-here"
    path = write_config(tmp_path, data)

    with pytest.raises(ConfigError, match="inline secret"):
        load_config(path)


def test_chainlog_to_mesh_requires_explicit_room_direction(tmp_path):
    data = base_config()
    data["chainlog_to_mesh"] = {"enabled": True, "room_id": "ops"}
    path = write_config(tmp_path, data)

    with pytest.raises(ConfigError, match="direction"):
        load_config(path)


def test_valid_chainlog_to_mesh_config(tmp_path):
    data = base_config()
    data["mesh"]["rooms"].append({"id": "summaries", "direction": "chainlog_to_mesh"})
    data["chainlog_to_mesh"] = {"enabled": True, "room_id": "summaries", "event_types": ["deploy.completed"]}
    path = write_config(tmp_path, data)

    config = load_config(path)

    assert config.chainlog_to_mesh.enabled is True
    assert config.chainlog_to_mesh.event_types == ("deploy.completed",)

