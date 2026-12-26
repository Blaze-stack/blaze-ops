# edgepower-capacity-oracle

`edgepower-capacity-oracle` is a deployable Python CLI/service for turning EdgePower Marketplace or Coordinator capacity data into ranked, operator-friendly capacity events.

It reads HTTP JSON APIs or local JSON files, normalizes different node and offer shapes, scores available compute, flags stale or overloaded nodes, stores every snapshot in SQLite, and publishes public-safe `edgepower.capacity` events to JSON, Chainlog, or Discord.

The tool is intentionally operational and narrow: it does not mine, execute host commands, run arbitrary remote jobs, or print secrets.

## Features

- HTTP JSON and local file sources for Marketplace/Coordinator-style payloads.
- Normalization for CPU, memory, GPU, price, load, jobs, region, status, and heartbeat fields.
- Health detection for stale heartbeats, overloaded nodes, low available capacity, and unavailable statuses.
- Capacity scoring with configurable weights for availability, CPU, memory, GPU, price, reliability, freshness, and network bandwidth.
- SQLite snapshot storage for auditability and trend export.
- Public-safe `edgepower.capacity` events that omit raw payloads, local paths, headers, webhook URLs, and API tokens.
- JSON, Chainlog HTTP POST, and Discord webhook outputs.
- `once`, `loop`, and `export` CLI modes.

## Install

From this project directory:

```powershell
python -m pip install -e .
```

Then run:

```powershell
edgepower-capacity-oracle --version
```

The package has no runtime dependencies outside the Python standard library. Python 3.9 or newer is required.

## Configuration

Copy `config.example.json` and edit it for your environment:

```powershell
Copy-Item config.example.json config.json
```

The example includes two disabled HTTP templates and two enabled local file sources:

```json
{
  "sources": [
    {
      "name": "marketplace-api",
      "type": "http",
      "enabled": false,
      "url": "https://marketplace.edgepower.example/api/v1/capacity/offers",
      "headers": {
        "Authorization": "Bearer ${EDGEPOWER_MARKETPLACE_TOKEN}"
      }
    },
    {
      "name": "local-marketplace-sample",
      "type": "local_json",
      "path": "examples/marketplace-offers.json"
    }
  ]
}
```

Relative paths are resolved from the config file location. Environment variables in strings are expanded by Python before use. Secrets may be used in HTTP headers, Chainlog tokens, and Discord webhook URLs, but they are never included in public events.

## Run Once

Use the local examples without publishing to network outputs:

```powershell
python -m edgepower_capacity_oracle once --config config.example.json --dry-run --json-output latest-event.json
```

This fetches all configured sources, stores a SQLite snapshot, writes `latest-event.json`, and prints a short safe summary.

## Run as a Service Loop

```powershell
edgepower-capacity-oracle loop --config config.json --interval 60
```

For supervisor-managed deployments, prefer one process per config:

### systemd

```ini
[Unit]
Description=EdgePower Capacity Oracle
After=network-online.target

[Service]
WorkingDirectory=/opt/edgepower-capacity-oracle
ExecStart=/opt/edgepower-capacity-oracle/.venv/bin/edgepower-capacity-oracle loop --config /etc/edgepower/capacity-oracle.json
Restart=always
RestartSec=5
Environment=EDGEPOWER_MARKETPLACE_TOKEN=redacted
Environment=EDGEPOWER_COORDINATOR_TOKEN=redacted
Environment=CHAINLOG_TOKEN=redacted
Environment=DISCORD_WEBHOOK_URL=redacted

[Install]
WantedBy=multi-user.target
```

### Windows Task Scheduler

Run at logon or boot with the project virtual environment:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "cd 'C:\edgepower-capacity-oracle'; .\.venv\Scripts\edgepower-capacity-oracle.exe loop --config .\config.json"
```

Keep tokens in user or machine environment variables rather than in the task command.

## Export Snapshots

```powershell
edgepower-capacity-oracle export --db edgepower-capacity.sqlite3 --latest --pretty
edgepower-capacity-oracle export --db edgepower-capacity.sqlite3 --limit 20
```

Exports contain only public event payloads. Detailed normalized offers and assessments stay in SQLite for local operator review.

## Scoring Model

Each node receives a 0-100 score. The default weights are:

| Factor | Default weight | Meaning |
| --- | ---: | --- |
| availability | 0.24 | Average free ratio across CPU, memory, and GPU where present |
| cpu | 0.18 | Free CPU compared with the best available node in the snapshot |
| memory | 0.16 | Free memory compared with the best available node in the snapshot |
| gpu | 0.14 | Free GPU compared with the best available node in the snapshot |
| price | 0.12 | Lower hourly USD price ranks higher |
| reliability | 0.08 | Source-provided reliability or health score, normalized to 0-1 |
| freshness | 0.06 | Heartbeat freshness within `stale_after_seconds` |
| network | 0.02 | Network Mbps compared with the best available node |

After the weighted score is computed:

- Stale nodes are multiplied by `0.25`.
- Overloaded or low-capacity nodes are multiplied by `0.55`.
- Unavailable nodes score `0`.

Staleness is detected when `updated_at`, `last_seen`, `lastSeen`, `heartbeat_at`, `seenAt`, or `timestamp` is missing or older than `stale_after_seconds`.

Overload is detected when CPU load, memory load, or job slot usage is above `overload_load_threshold`, or when available capacity falls below `min_available_ratio`.

## Public Event Shape

The published event type is always `edgepower.capacity`:

```json
{
  "type": "edgepower.capacity",
  "version": "1.0",
  "observed_at": "2026-06-18T12:30:00Z",
  "snapshot_id": "cap_abc123...",
  "summary": {
    "total_nodes": 4,
    "healthy_nodes": 2,
    "stale_nodes": 1,
    "overloaded_nodes": 1,
    "capacity_pressure": "watch"
  },
  "rankings": [
    {
      "rank": 1,
      "public_node_id": "node_3f1a7f2e0a9c",
      "region": "us-central",
      "score": 91.24,
      "flags": ["healthy"]
    }
  ]
}
```

By default, node identifiers are hashed with `public_event.node_id_salt`. Set `node_id_mode` to `plain` only if your node IDs are already safe to publish. IP addresses, paths, and account-like IDs are still hashed.

## Chainlog Output

Enable Chainlog output in config:

```json
{
  "type": "chainlog",
  "enabled": true,
  "url": "https://chainlog.example/api/events",
  "token": "${CHAINLOG_TOKEN}"
}
```

The oracle sends the public event as JSON with `Authorization: Bearer ...` when a token is configured. The token is used only for the POST request and never appears in the event, logs, or CLI output.

## Discord Output

Enable Discord output in config:

```json
{
  "type": "discord",
  "enabled": true,
  "webhook_url": "${DISCORD_WEBHOOK_URL}"
}
```

Discord receives a compact summary plus the top ranked nodes by public ID, region, score, and flags. `allowed_mentions` is disabled to avoid accidental pings.

## Testing

Run the local test suite:

```powershell
python -m unittest discover -s tests
```

The tests cover source parsing, normalization, scoring, stale and overloaded detection, SQLite persistence, CLI export, and public event safety. No tests use live network calls.

## Source Safety

This project only reads configured JSON sources and writes local SQLite/JSON outputs or explicit event POSTs. It does not:

- start miners,
- execute shell commands,
- execute remote workloads,
- expose API headers or webhook URLs,
- store raw source payloads in public events.

That boundary is deliberate so the oracle can safely support distributed compute operations without becoming a remote execution surface.
