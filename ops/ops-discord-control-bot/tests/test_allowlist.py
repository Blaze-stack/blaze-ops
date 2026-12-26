from ops_discord_control_bot.allowlist import Principal, is_allowed
from ops_discord_control_bot.config import load_config


def _config(**overrides: str):
    env = {"DISCORD_BOT_TOKEN": "bot-token"}
    env.update(overrides)
    return load_config(env)


def test_no_allowlist_is_open() -> None:
    assert is_allowed(_config(), Principal(user_id=1, guild_id=2))


def test_user_allowlist() -> None:
    config = _config(DISCORD_ALLOWED_USER_IDS="42")

    assert is_allowed(config, Principal(user_id=42))
    assert not is_allowed(config, Principal(user_id=7))


def test_guild_allowlist() -> None:
    config = _config(DISCORD_ALLOWED_GUILD_IDS="99")

    assert is_allowed(config, Principal(user_id=1, guild_id=99))
    assert not is_allowed(config, Principal(user_id=1, guild_id=100))


def test_role_allowlist() -> None:
    config = _config(DISCORD_ALLOWED_ROLE_IDS="555")

    assert is_allowed(config, Principal(user_id=1, role_ids=frozenset({555, 777})))
    assert not is_allowed(config, Principal(user_id=1, role_ids=frozenset({777})))
