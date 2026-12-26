# Mesh Relay Client

Mesh Relay Client is a small deployable Python CLI for a Mesh Relay server. It posts messages, lists room messages, verifies room hash chains, and can listen for new messages over WebSocket when the optional listener dependency is installed.

The client does not capture credentials, run commands, automate spam, or add tracking. It only sends the relay requests explicitly requested from the CLI.

## Commands

- `post`: post one message to a room.
- `list`: list messages from a room.
- `verify`: verify the room hash-chain summary returned by the relay.
- `listen`: listen for new room messages with WebSocket, or use `--poll` for HTTP polling.

## Install

From this directory on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

With WebSocket listening support:

```powershell
python -m pip install -e ".[listen]"
```

From this directory on Linux or macOS:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

With WebSocket listening support:

```bash
python -m pip install -e '.[listen]'
```

## Configuration

Required configuration can come from flags, environment variables, or a local profile file.

Flags:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice list
```

Environment variables:

- `MESH_RELAY_URL`: relay base URL, for example `http://localhost:8000`.
- `MESH_RELAY_ROOM`: default room.
- `MESH_RELAY_SENDER`: default sender name.
- `MESH_RELAY_POST_SECRET`: optional secret for protected posting.
- `MESH_RELAY_POST_SHARED_SECRET`: also accepted for compatibility with the server environment name.
- `MESH_RELAY_PROFILES`: optional path to a profiles JSON file.

Windows PowerShell:

```powershell
$env:MESH_RELAY_URL = "http://localhost:8000"
$env:MESH_RELAY_ROOM = "general"
$env:MESH_RELAY_SENDER = "alice"
mesh-relay list
```

Linux or macOS:

```bash
export MESH_RELAY_URL=http://localhost:8000
export MESH_RELAY_ROOM=general
export MESH_RELAY_SENDER=alice
mesh-relay list
```

## Profiles

By default, profiles are read from `~/.mesh-relay-client/profiles.json`. Use `--profiles-file` or `MESH_RELAY_PROFILES` to point somewhere else.

Example:

```json
{
  "profiles": {
    "default": {
      "base_url": "http://localhost:8000",
      "room": "general",
      "sender": "alice"
    },
    "ops": {
      "url": "https://relay.example.com",
      "room": "ops",
      "sender": "edie",
      "post_secret": "change-me"
    }
  }
}
```

Use a profile:

```bash
mesh-relay --profile ops list
```

## Examples

Post a message:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice post "hello mesh"
```

Post from stdin:

```bash
echo "deployed the relay" | mesh-relay --url http://localhost:8000 --room general --sender alice post
```

Post with a shared secret:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice --post-secret change-me post "private write"
```

List messages:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice list --limit 25
```

List messages after a sequence:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice list --after 10
```

Verify the room hash chain:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice verify
```

Print JSON:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice --json verify
```

Listen over WebSocket:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice listen
```

If you do not install the optional WebSocket dependency, use the polling fallback:

```bash
mesh-relay --url http://localhost:8000 --room general --sender alice listen --poll --interval 2
```

## Relay API

The client expects the Mesh Relay server API:

- `POST /rooms/{room}/messages`
- `GET /rooms/{room}/messages`
- `GET /rooms/{room}/verify`
- `WS /rooms/{room}/ws`

For protected posting, the client sends `X-Mesh-Relay-Secret` when `--post-secret` or a secret environment variable/profile value is configured.

## Development

Install test dependencies:

```bash
python -m pip install -e ".[dev]"
```

Run tests:

```bash
pytest
```

Run the CLI after editable install:

```bash
python -m mesh_relay_client --help
```

Run the CLI from a checkout without installing by adding `src` to `PYTHONPATH`:

```bash
PYTHONPATH=src python -m mesh_relay_client --help
```
