from argparse import Namespace

import pytest

from mesh_relay_client.config import load_profiles, resolve_config


def test_resolve_config_prefers_flags_then_env_then_profile():
    args = Namespace(
        url="http://flag.example",
        room=None,
        sender="flag-sender",
        post_secret=None,
        profile="default",
    )
    env = {
        "MESH_RELAY_URL": "http://env.example",
        "MESH_RELAY_ROOM": "env-room",
        "MESH_RELAY_SENDER": "env-sender",
        "MESH_RELAY_POST_SECRET": "env-secret",
    }
    profiles = {"default": {"room": "profile-room", "sender": "profile-sender"}}

    config = resolve_config(args=args, env=env, profiles=profiles)

    assert config.base_url == "http://flag.example"
    assert config.room == "env-room"
    assert config.sender == "flag-sender"
    assert config.post_secret == "env-secret"


def test_resolve_config_uses_named_profile():
    args = Namespace(url=None, room=None, sender=None, post_secret=None, profile="work")
    profiles = {
        "work": {
            "base_url": "http://relay.local/",
            "room": "ops",
            "sender": "edie",
            "post_secret": "secret",
        }
    }

    config = resolve_config(args=args, env={}, profiles=profiles)

    assert config.base_url == "http://relay.local"
    assert config.room == "ops"
    assert config.sender == "edie"
    assert config.post_secret == "secret"


def test_resolve_config_reports_missing_fields():
    args = Namespace(url=None, room=None, sender=None, post_secret=None, profile="default")

    with pytest.raises(ValueError, match="missing required config: url, room, sender"):
        resolve_config(args=args, env={}, profiles={})


def test_load_profiles_accepts_wrapped_profiles_object(tmp_path):
    profiles_file = tmp_path / "profiles.json"
    profiles_file.write_text(
        '{"profiles":{"default":{"url":"http://localhost:8000","room":"general","sender":"alice"}}}',
        encoding="utf-8",
    )

    profiles = load_profiles(profiles_file)

    assert profiles["default"]["room"] == "general"
