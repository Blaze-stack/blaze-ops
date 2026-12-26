import pytest

from ops_discord_control_bot.config import load_config


def test_load_config_parses_ids_and_urls() -> None:
    config = load_config(
        {
            "DISCORD_BOT_TOKEN": "bot-token",
            "DISCORD_ALLOWED_GUILD_IDS": "123, 456",
            "DISCORD_ALLOWED_USER_IDS": "789",
            "DISCORD_ALLOWED_ROLE_IDS": "101112,",
            "CHAINLOG_URL": "https://chainlog.example.com/",
            "EDGEPOWER_COORDINATOR_URL": "",
            "OPS_HTTP_TIMEOUT_SECONDS": "3.5",
        }
    )

    assert config.discord_bot_token == "bot-token"
    assert config.allowed_guild_ids == frozenset({123, 456})
    assert config.allowed_user_ids == frozenset({789})
    assert config.allowed_role_ids == frozenset({101112})
    assert config.chainlog_url == "https://chainlog.example.com"
    assert config.edgepower_coordinator_url is None
    assert config.http_timeout_seconds == 3.5


def test_load_config_requires_token() -> None:
    with pytest.raises(ValueError, match="DISCORD_BOT_TOKEN"):
        load_config({})


def test_load_config_rejects_bad_ids() -> None:
    with pytest.raises(ValueError, match="non-numeric"):
        load_config(
            {
                "DISCORD_BOT_TOKEN": "bot-token",
                "DISCORD_ALLOWED_USER_IDS": "abc",
            }
        )
