# Machine Fleet Agent

Machine Fleet Agent is a small Python CLI/service-style tool that publishes privacy-preserving machine health events to Chainlog Server or Public Ops Status compatible `/events` endpoints. It can also write local JSON snapshots for cron, Task Scheduler, or offline collection.

It deliberately avoids credential capture and invasive telemetry. By default it does not collect usernames, environment variables, secrets, hostnames, IP addresses, browser data, process lists, process command lines, keystrokes, or arbitrary command output.

## Collected Telemetry

- CPU logical and physical counts
- Memory total and available bytes
- Disk total, used, free, and percent for configured paths
- OS name, release, version, architecture, and Python version
- Uptime seconds when available from `psutil.boot_time()`
- Agent version and timestamp

If `NODE_ID` is not provided, the agent reports `anonymous`. It does not derive an identifier from hostname, MAC address, IP address, username, or hardware serials.

## Install

```powershell
cd "C:\Users\Bigbo\OneDrive\Documents\github revamp\machine-fleet-agent"
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install .
```

Linux/macOS:

```sh
cd machine-fleet-agent
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install .
```

## CLI Usage

Run once and print JSON to stdout:

```sh
machine-fleet-agent --once
```

Write a local JSON snapshot:

```sh
machine-fleet-agent --once --output-json ./machine-health.json --path / --path /var
```

Post to Chainlog/Public Ops Status:

```sh
CHAINLOG_URL=https://status.example.com machine-fleet-agent --once --node-id edge-node-01
```

Loop every 60 seconds:

```sh
machine-fleet-agent --loop --interval 60 --path / --output-json ./latest-health.json
```

## Configuration

Flags override environment variables.

| Setting | Flag | Environment | Default |
| --- | --- | --- | --- |
| Endpoint base URL | `--chainlog-url` | `CHAINLOG_URL` | unset |
| Public node id | `--node-id` | `NODE_ID` | `anonymous` |
| Poll interval seconds | `--interval` | `MACHINE_FLEET_INTERVAL` or `INTERVAL_SECONDS` | `60` |
| Run once | `--once` | `MACHINE_FLEET_ONCE=true` | default mode |
| Run forever | `--loop` | `MACHINE_FLEET_LOOP=true` | off |
| Disk paths | `--path` repeatable | `MACHINE_FLEET_PATHS` separated by `;` on Windows or `:` elsewhere | system root |
| JSON output file | `--output-json` | `MACHINE_FLEET_OUTPUT_JSON` or `OUTPUT_JSON` | unset |
| Request timeout seconds | `--timeout` | `MACHINE_FLEET_TIMEOUT` | `10` |

The agent posts to `<CHAINLOG_URL>/events`, trimming any trailing slash from `CHAINLOG_URL`.

## Event Shape

The published event is intentionally public-safe:

```json
{
  "kind": "machine.health",
  "node_id": "edge-node-01",
  "timestamp": "2026-06-18T06:00:00Z",
  "metadata": {
    "agent": {"name": "machine-fleet-agent", "version": "0.1.0"},
    "system": {"os": "Linux", "release": "6.8.0", "version": "...", "machine": "x86_64", "python": "3.12.0"},
    "cpu": {"logical_count": 8, "physical_count": 4},
    "memory": {"total_bytes": 34359738368, "available_bytes": 17179869184},
    "disks": [{"path": "/", "total_bytes": 1000000000, "used_bytes": 500000000, "free_bytes": 500000000, "percent": 50.0}],
    "uptime_seconds": 123456
  }
}
```

## Windows Scheduled Task

Create a once-per-minute scheduled task that writes a local JSON file and posts if `CHAINLOG_URL` is set in the command:

```powershell
$Project = "C:\Users\Bigbo\OneDrive\Documents\github revamp\machine-fleet-agent"
$Python = "$Project\.venv\Scripts\python.exe"
$Out = "$Project\machine-health.json"
$Args = "-m machine_fleet_agent --once --path C:\ --output-json `"$Out`" --chainlog-url https://status.example.com --node-id edge-win-01"
$Action = New-ScheduledTaskAction -Execute $Python -Argument $Args -WorkingDirectory $Project
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "Machine Fleet Agent" -Action $Action -Trigger $Trigger -Description "Publishes privacy-preserving machine health telemetry."
```

Use Windows Credential Manager or machine-level protected configuration for any endpoint credentials added by a reverse proxy. This agent itself does not read or store credentials.

## systemd Service

`/etc/systemd/system/machine-fleet-agent.service`:

```ini
[Unit]
Description=Machine Fleet Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/machine-fleet-agent
Environment=CHAINLOG_URL=https://status.example.com
Environment=NODE_ID=edge-linux-01
ExecStart=/opt/machine-fleet-agent/.venv/bin/machine-fleet-agent --loop --interval 60 --path / --output-json /var/lib/machine-fleet-agent/latest.json
Restart=always
RestartSec=10
User=machine-fleet
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/machine-fleet-agent

[Install]
WantedBy=multi-user.target
```

Enable it:

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now machine-fleet-agent.service
```

## Docker

Build:

```sh
docker build -t machine-fleet-agent .
```

Run once:

```sh
docker run --rm -e CHAINLOG_URL=https://status.example.com machine-fleet-agent --once --path /
```

## Development

Run tests with only the standard library test runner:

```sh
python -m unittest discover -s tests
```

Run locally from source:

```sh
python -m pip install -e .
python -m machine_fleet_agent --once
```

## Security and Privacy Boundaries

- No credential capture.
- No keylogging.
- No arbitrary command execution.
- No default collection of usernames, hostnames, IPs, environment variables, secrets, browser data, process lists, or process command lines.
- Disk collection is limited to paths you configure or the OS root path.
- HTTP publishing uses a simple POST to `/events`; authentication should be handled by endpoint-side network controls or deployment-specific wrappers.
