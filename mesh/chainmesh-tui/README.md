# chainmesh-tui

`chainmesh-tui` is a practical terminal dashboard and HTTP client for the Chainlog + Mesh Relay ecosystem. It fetches Chainlog events and Mesh Relay room messages, verifies hash-chain continuity when records include `prev`/`hash` style fields, filters locally, renders readable terminal tables, and can post a Mesh Relay message when explicitly requested.

It is intentionally small and dependency-light: the runtime uses the Python standard library only. That makes it useful as a fallback client on servers, workstations, CI jobs, and incident-response shells where a browser UI or richer TUI stack is unavailable.

## Features

- Fetch Chainlog events over HTTP.
- List Mesh Relay rooms and fetch room messages over HTTP.
- Verify continuity for adjacent records that include hash and previous-hash fields.
- Search and filter records locally without additional server support.
- Render clean ASCII tables and verification summaries in narrow or wide terminals.
- Post a Mesh Relay message with explicit CLI intent.
- Watch Chainlog or Mesh Relay streams with polling, deduplication, and no curses dependency.
- Use multiple config profiles without storing secrets in config files.

## Install

From this project directory:

```powershell
python -m pip install -e .
```

Then run:

```powershell
chainmesh --help
```

For a no-install development run:

```powershell
$env:PYTHONPATH = "src"
python -m chainmesh_tui --help
```

## Configuration

Copy `config.example.json` to a local path such as `chainmesh.json`, then change the URLs and token environment variable names for your deployment.

```json
{
  "active_profile": "local",
  "profiles": {
    "local": {
      "chainlog": {
        "base_url": "http://localhost:8080",
        "token_env": "CHAINLOG_TOKEN",
        "endpoints": {
          "events": "/events"
        }
      },
      "mesh": {
        "base_url": "http://localhost:8787",
        "token_env": "MESH_RELAY_TOKEN",
        "endpoints": {
          "rooms": "/rooms",
          "messages": "/rooms/{room}/messages",
          "post_message": "/rooms/{room}/messages"
        }
      }
    }
  }
}
```

Tokens are read from environment variables at request time. They are not printed by the CLI.

```powershell
$env:CHAINLOG_TOKEN = "..."
$env:MESH_RELAY_TOKEN = "..."
```

You can select profiles with `--profile`:

```powershell
chainmesh --config .\chainmesh.json --profile staging events --limit 20
```

## Examples

Fetch recent Chainlog events:

```powershell
chainmesh --config .\chainmesh.json events --limit 25
```

Search local results after fetching:

```powershell
chainmesh --config .\chainmesh.json events --limit 100 --search deploy
```

List Mesh Relay rooms:

```powershell
chainmesh --config .\chainmesh.json rooms
```

Fetch room messages:

```powershell
chainmesh --config .\chainmesh.json messages ops --limit 50 --search incident
```

Verify Chainlog continuity:

```powershell
chainmesh --config .\chainmesh.json verify --source chainlog --limit 100
```

Verify a Mesh Relay room:

```powershell
chainmesh --config .\chainmesh.json verify --source mesh --room ops --limit 100
```

Verify exported JSON without network access:

```powershell
chainmesh verify --file .\events.json
```

Post a Mesh Relay message:

```powershell
chainmesh --config .\chainmesh.json post ops "handoff complete: queue drained"
```

Preview a post without sending it:

```powershell
chainmesh --config .\chainmesh.json post ops "checking route" --dry-run
```

Watch Chainlog with polling:

```powershell
chainmesh --config .\chainmesh.json watch --source chainlog --interval 5
```

Watch a Mesh Relay room:

```powershell
chainmesh --config .\chainmesh.json watch --source mesh --room ops --interval 5
```

## Screenshots

Events table:

```text
Chainlog events (3)
+----------------------+----------+----------+----------+--------------+--------------+
| time                 | id       | type     | actor    | hash         | prev         |
+----------------------+----------+----------+----------+--------------+--------------+
| 2026-06-18T12:00:00Z | evt-103  | deploy   | edie     | 1b7f9e...    | 9a0c11...    |
| 2026-06-18T12:01:10Z | evt-104  | relay    | worker-2 | 2a98cb...    | 1b7f9e...    |
| 2026-06-18T12:02:04Z | evt-105  | verify   | edie     | e00aa2...    | 2a98cb...    |
+----------------------+----------+----------+----------+--------------+--------------+
```

Verification summary:

```text
Hash-chain verification
Status: OK
Records scanned: 3
Continuity checks: 2
First hash: 1b7f9e...
Last hash: e00aa2...
Duplicates: 0
Gaps: 0
Records without hash: 0
Records without prev: 1
```

Mesh messages:

```text
Mesh messages: ops (2)
+----------------------+----------+-----------+-----------------------------+--------------+
| time                 | room     | author    | text                        | hash         |
+----------------------+----------+-----------+-----------------------------+--------------+
| 2026-06-18T12:05:00Z | ops      | edie      | queue drained               | 8d1ab7...    |
| 2026-06-18T12:05:08Z | ops      | relay-01  | ack from room ops           | c83301...    |
+----------------------+----------+-----------+-----------------------------+--------------+
```

## Integration Notes

`chainmesh-tui` expects JSON HTTP endpoints. Response bodies may be plain arrays or objects that contain one of `events`, `messages`, `rooms`, `items`, `data`, or `results`. This keeps the client compatible with common Chainlog and Mesh Relay shapes.

Default endpoint names:

- Chainlog events: `chainlog.endpoints.events`
- Mesh rooms: `mesh.endpoints.rooms`
- Mesh messages: `mesh.endpoints.messages`
- Mesh post: `mesh.endpoints.post_message`

Room endpoints should use `{room}` where the room identifier belongs. The CLI URL-encodes the room value before interpolation.

Hash-chain verification is continuity-focused. It checks adjacent records when the previous record has a hash field and the current record has a previous-hash field. It recognizes common names such as `hash`, `event_hash`, `message_hash`, `prev`, `prev_hash`, `previous_hash`, and `parent_hash`. Missing hash fields are reported as unverified records instead of being silently treated as valid.

Posting uses a JSON body with:

```json
{
  "text": "message text",
  "author": "optional author",
  "metadata": {
    "optional": "object"
  }
}
```

The tool does not store tokens, does not print authorization headers, and does not run background automation. `watch` is a foreground polling command and exits on `Ctrl+C`.
