# Ops Discord Control Bot

Official Discord bot for inspecting and controlling the public ops stack with slash commands. This is a bot-token based `discord.py` application, not a selfbot.

## Commands

- `/ops health` checks configured service health endpoints.
- `/ops chainlog_recent` reads recent Chainlog events.
- `/ops edgepower_job kind payload_json` creates an EdgePower job.
- `/ops status` reads Public Ops Status.
- `/ops mesh_post room message` posts to Mesh Relay.

## Configuration

Required:

- `DISCORD_BOT_TOKEN`: official Discord bot token.

Optional allowlists, each as comma-separated Discord snowflake IDs:

- `DISCORD_ALLOWED_GUILD_IDS`
- `DISCORD_ALLOWED_USER_IDS`
- `DISCORD_ALLOWED_ROLE_IDS`

Optional service base URLs:

- `CHAINLOG_URL`
- `EDGEPOWER_COORDINATOR_URL`
- `PUBLIC_OPS_STATUS_URL`
- `MESH_RELAY_URL`

If all allowlists are empty, commands are open to any user who can access the bot. For production, set at least one guild, user, or role allowlist.

## Local Run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test]"
Copy-Item .env.example .env
# Fill in DISCORD_BOT_TOKEN and allowlists.
ops-discord-control-bot
```

The bot syncs slash commands when it connects. For faster command propagation during development, set `DISCORD_ALLOWED_GUILD_IDS` to your test guild ID.

## Docker

```powershell
docker build -t ops-discord-control-bot .
docker run --rm --env-file .env ops-discord-control-bot
```

## Test

```powershell
pip install -e ".[test]"
pytest -q
```

Tests use mocked HTTP transports and do not require a Discord token.

## Safety Notes

- Uses only official Discord bot authentication via `DISCORD_BOT_TOKEN`.
- Does not support user tokens or selfbot behavior.
- Does not include spam, raid, token scraping, credential harvesting, or mass-DM tooling.
- EdgePower command payloads must be JSON objects and job kinds are limited to the coordinator's documented safe kinds: `echo`, `sha256`, `sleep`, and `checksum`.
