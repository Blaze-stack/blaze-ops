# mesh-room-bridge

`mesh-room-bridge` is a deployable Python CLI/service that bridges configured Mesh Relay rooms into public-safe Chainlog events, optional Discord webhooks, and local JSONL/SQLite history.

It is intentionally conservative:

- No selfbot or user-token behavior.
- No secret scraping.
- No token printing.
- No live network calls in tests.
- Chainlog-to-Mesh posting is disabled unless explicitly configured.

## What It Does

- Polls configured Mesh Relay rooms.
- Verifies claimed message hashes when present, and computes a SHA-256 hash for every message.
- Optionally verifies HMAC-SHA256 signatures when Mesh messages include signatures and `signature_secret_env` is configured.
- Deduplicates by message id and message hash.
- Redacts configured regular-expression patterns before publishing or storing mapped public events.
- Stores local SQLite history for audit/export.
- Publishes selected room activity to Chainlog, Discord, and/or JSONL.
- Optionally polls Chainlog and posts redacted summaries into a configured Mesh Relay room.

## Install

From this project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

For runtime-only installs:

```powershell
python -m pip install .
```

## Configure

Start from the example:

```powershell
Copy-Item config.example.json config.json
```

Set credentials with environment variables rather than placing secrets in the config file:

```powershell
$env:MESH_RELAY_TOKEN = "<redacted-mesh-token>"
$env:CHAINLOG_TOKEN = "<redacted-chainlog-token>"
$env:DISCORD_WEBHOOK_URL = "<redacted-discord-webhook-url>"
```

Important config sections:

- `mesh.base_url`: Mesh Relay API base URL.
- `mesh.token_env`: environment variable containing a Mesh Relay bearer token.
- `mesh.rooms`: rooms to poll and their bridge direction.
- `chainlog.base_url`: Chainlog API base URL.
- `chainlog.token_env`: environment variable containing a Chainlog bearer token.
- `outputs`: local history and publish destinations.
- `redaction.patterns`: regexes applied before event publication and history storage.
- `chainlog_to_mesh`: explicit opt-in for posting Chainlog summaries back to Mesh.

## Bridge Directions

Each room supports one of these `direction` values:

- `mesh_to_chainlog`: poll Mesh and publish public-safe events outward.
- `chainlog_to_mesh`: do not publish Mesh outward; only receive configured Chainlog summaries.
- `both`: allow both directions.
- `off`: keep the room in config without moving messages.

Chainlog-to-Mesh is additionally gated by:

```json
{
  "chainlog_to_mesh": {
    "enabled": true,
    "room_id": "ops-public",
    "event_types": ["deploy.completed", "incident.created"]
  }
}
```

This double opt-in prevents accidental echoing or unsafe automation.

## CLI

Validate config:

```powershell
mesh-room-bridge --config config.json validate
```

Run one polling pass:

```powershell
mesh-room-bridge --config config.json once
```

Run as a service loop:

```powershell
mesh-room-bridge --config config.json loop --interval 30
```

Export SQLite history to JSONL:

```powershell
mesh-room-bridge --config config.json export --output exports\mesh-events.jsonl
```

You can also use the module entry point:

```powershell
python -m mesh_room_bridge --config config.json once
```

## Redaction Model

Redaction happens before mapped events are published or recorded in the event history table. Patterns are configured as named regular expressions:

```json
{
  "name": "email",
  "pattern": "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b",
  "replacement": "[REDACTED_EMAIL]"
}
```

The mapper stores the redacted message text, redaction names, integrity metadata, room id, actor label, and public-safe summary. It does not store bearer tokens or webhook URLs.

## Dedupe Model

For each Mesh message, the bridge computes:

- A room-scoped id key when the message has `id`, `message_id`, or `uuid`.
- A room-scoped SHA-256 hash key for the canonical message body.

If either key has already been seen, the message is skipped. New messages are recorded in SQLite with all dedupe aliases, allowing the bridge to survive restarts without republishing the same room activity.

## Message Integrity

The bridge always computes a SHA-256 hash from the canonical message body. If a Mesh message includes one of these fields, the computed hash is compared:

- `sha256`
- `hash`
- `content_hash`
- `message_hash`

If a message includes `signature` or `hmac_sha256` and `mesh.signature_secret_env` is configured, the bridge verifies the signature as HMAC-SHA256 over the same canonical message body.

## Output Destinations

### Chainlog

Publishes mapped events with:

- `POST {chainlog.base_url}{chainlog.ingest_path}`
- `Authorization: Bearer $CHAINLOG_TOKEN` when configured

### Discord

Posts a compact public-safe summary to the configured webhook when both `discord.enabled` and `outputs.publish_discord` are true. Mentions are neutralized before sending.

### JSONL

Appends each public-safe mapped event to `outputs.jsonl_path` when `outputs.write_jsonl` is true.

### SQLite

SQLite is always used for dedupe and local history. The default path is `data/history.sqlite3`.

## Deployment Notes

For a small server or VM, install the package in a virtual environment and run:

```powershell
mesh-room-bridge --config C:\srv\mesh-room-bridge\config.json loop --interval 30
```

On Linux with systemd, use an equivalent `ExecStart` command and provide environment variables through an environment file. On Windows, use Task Scheduler or a service wrapper and configure credentials as machine/user environment variables.

Recommended operational settings:

- Keep `outputs.sqlite_path` on persistent storage.
- Keep `outputs.write_jsonl` enabled for a simple replay/export trail.
- Use restrictive room directions and event type filters.
- Rotate API tokens outside the config file.
- Review redaction patterns before enabling Discord or public Chainlog publishing.

## Development

Run tests:

```powershell
python -m pytest
```

Build metadata check:

```powershell
python -m pip install -e ".[dev]"
mesh-room-bridge --help
```

