# Chainlog Monitor Agent

`chainlog-monitor-agent` is a deployable Python uptime and synthetic monitoring agent for public operations surfaces. It runs one-shot checks for cron/CI style use, or a long-running loop for small hosts, and emits public-safe monitor events that fit Chainlog and Public Ops Status workflows.

It uses only the Python standard library at runtime. There are no secret defaults, no shell command execution, no random network scanning, and no credential collection.

## Features

- HTTP/HTTPS probes with status-code, content, timeout, and latency checks.
- Simple TCP connect probes for explicit host/port availability checks.
- One-shot and service loop modes.
- Local JSONL history with size rotation.
- Public-safe event payloads for console JSON, Chainlog event POSTs, and Discord webhooks.
- Disabled-by-default external outputs in the example config.
- Stdlib `unittest` suite with local fake HTTP/TCP servers and mocked webhook delivery.

## Install

From this project directory:

```powershell
python -m pip install .
```

For editable local development:

```powershell
python -m pip install -e .
```

The install exposes:

```powershell
chainlog-monitor-agent --help
```

You can also run without installing while inside the repository:

```powershell
python -m chainlog_monitor_agent.cli --help
```

## Configure

Copy the example and edit it for your endpoints:

```powershell
Copy-Item config.example.json config.json
```

The config has three sections:

- `settings`: loop interval, default timeout, local history file, history rotation size, and user agent.
- `monitors`: explicit HTTP or TCP targets to probe.
- `outputs`: console, Chainlog, or Discord destinations.

External outputs can be disabled while you tune checks:

```json
{
  "type": "chainlog",
  "enabled": false,
  "url": "https://chainlog.example.com/events",
  "token_env": "CHAINLOG_TOKEN",
  "send": "failures"
}
```

When `enabled` is `true`, prefer environment variables for secrets:

```powershell
$env:CHAINLOG_TOKEN = "..."
$env:CHAINLOG_MONITOR_DISCORD_WEBHOOK = "..."
```

Then configure:

```json
{
  "type": "discord",
  "enabled": true,
  "webhook_url_env": "CHAINLOG_MONITOR_DISCORD_WEBHOOK",
  "send": "failures"
}
```

Supported monitor fields:

| Field | Applies to | Notes |
| --- | --- | --- |
| `name` | all | Stable display/event name. |
| `type` | all | `http` or `tcp`. |
| `timeout_seconds` | all | Overrides `settings.timeout_seconds`. |
| `latency_warn_ms` | all | Marks a successful probe as `degraded` when exceeded. |
| `latency_fail_ms` | all | Marks a successful probe as `degraded` with stronger message when exceeded. |
| `public_target` | all | Optional safe label used in outbound events instead of the raw target. |
| `url` | http | Must be `http` or `https`; query strings are stripped from outbound events. |
| `method` | http | `GET` or `HEAD`. |
| `expected_statuses` | http | List of accepted HTTP statuses. |
| `expect_text` | http | Required substring in the response body. |
| `reject_text` | http | Substring that must not appear in the response body. |
| `headers` | http | Optional request headers; never included in events/history. |
| `host` / `port` | tcp | One explicit host and one explicit port. CIDR/range/wildcard targets are rejected. |

## Run

Validate config without probing:

```powershell
chainlog-monitor-agent --config config.json --validate-config
```

Run one check pass:

```powershell
chainlog-monitor-agent --config config.json --mode once
```

Run one check pass without sending external webhooks:

```powershell
chainlog-monitor-agent --config config.json --mode once --dry-run
```

Run continuously:

```powershell
chainlog-monitor-agent --config config.json --mode loop
```

Return a non-zero exit code when any monitor is degraded/down:

```powershell
chainlog-monitor-agent --config config.json --mode once --fail-on-problem
```

## Event Shape

Chainlog receives one JSON document per emitted event:

```json
{
  "source": "chainlog-monitor-agent",
  "kind": "monitor.check",
  "version": "1",
  "timestamp": "2026-06-18T12:00:00Z",
  "severity": "warning",
  "message": "Monitor chainlog-health is degraded: HTTP status 500 not in [200]",
  "monitor": "chainlog-health",
  "status": "degraded",
  "probe": "http",
  "target": "https://chainlog.example.com/health",
  "url": "https://chainlog.example.com/health",
  "latency_ms": 84.23,
  "raw": {
    "status_code": 500,
    "expected_statuses": [200],
    "content_ok": true
  }
}
```

Outbound events intentionally exclude request headers, response bodies, URL query strings, authorization tokens, and webhook URLs.

Discord messages are short text summaries with `allowed_mentions: {"parse": []}` so monitor names cannot trigger broad mentions.

## Local History

Each probe result is appended to the configured JSONL file. History records are public-safe and omit response bodies and request headers. When `history_max_bytes` is exceeded, the current file is rotated to `<history_file>.1`.

Example line:

```json
{"checked_at":"2026-06-18T12:00:00Z","monitor":"chainlog-health","probe":"http","status":"up","severity":"info","target":"https://chainlog.example.com/health","latency_ms":42.1,"status_code":200,"message":"Monitor chainlog-health is up"}
```

## Deployment Notes

For a small VM or Windows host, install the package in a virtual environment and run loop mode with a service manager:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
chainlog-monitor-agent --config C:\path\to\config.json --mode loop
```

For scheduled one-shot checks, run:

```powershell
chainlog-monitor-agent --config C:\path\to\config.json --mode once --fail-on-problem
```

For containers, copy this directory into an image with Python 3.9+ and use the console script as the entrypoint. Mount the config and history path as volumes when you want persistent history.

## Safety And Privacy

- Monitor targets are explicit; the config loader rejects CIDR, wildcard, host ranges, and multi-port TCP definitions.
- The agent never runs shell commands.
- The agent never reads browser, OS, git, cloud, or Discord credentials.
- Secrets should be supplied through environment variables such as `token_env` and `webhook_url_env`.
- Public events strip URL query strings/fragments and never include request headers or response bodies.
- Keep `public_target` generic for private services, for example `internal-api:443` instead of a sensitive hostname.
- Discord output disables broad mentions.

## Tests

```powershell
python -m unittest discover -s tests
```

The tests use local fake HTTP/TCP servers and mocked outbound POST functions; they do not contact Chainlog, Discord, or external endpoints.
