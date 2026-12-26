# Ops Briefing AI

Deployable FastAPI service and CLI that reads Chainlog, Public Ops Status, EdgePower, or local JSON/JSONL events and produces concise operations briefings.

Local rule-based summarization is the default. An optional provider-neutral LLM HTTP endpoint can be enabled with `LLM_API_URL` and `LLM_API_KEY`. The project never hardcodes provider secrets and does not print configured credentials.

## Features

- Inputs: Chainlog `/events`, Public Ops Status `/api/status`, EdgePower `/events`, local JSON, local JSONL, or inline API events.
- Outputs: Markdown or JSON briefing with incidents, changes, failed jobs, unhealthy monitors, and next actions.
- Optional Chainlog posting as an `ops.briefing` event.
- Optional Discord webhook delivery.
- No command execution or secret scraping.

## Install

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Configuration

All configuration is environment based.

| Variable | Required | Purpose |
| --- | --- | --- |
| `CHAINLOG_EVENTS_URL` | No | Default Chainlog `/events` source URL. |
| `PUBLIC_OPS_STATUS_URL` | No | Default Public Ops Status `/api/status` source URL. |
| `EDGEPOWER_EVENTS_URL` | No | Default EdgePower `/events` source URL. |
| `LLM_API_URL` | No | Optional provider-neutral HTTP endpoint for briefing summary enhancement. |
| `LLM_API_KEY` | No | Bearer token for `LLM_API_URL`. |
| `LLM_MODEL` | No | Optional model identifier sent as `model` to the LLM endpoint. |
| `CHAINLOG_POST_URL` | No | Optional Chainlog event creation URL. |
| `CHAINLOG_API_KEY` | No | Optional Bearer token for posting to Chainlog. |
| `DISCORD_WEBHOOK_URL` | No | Optional Discord webhook URL. |
| `REQUEST_TIMEOUT_SECONDS` | No | HTTP timeout, default `10`. |

Do not commit `.env` files. The `.gitignore` excludes them.

## Run the Service

```bash
uvicorn ops_briefing_ai.service:app --host 0.0.0.0 --port 8000
```

Health check:

```bash
curl http://localhost:8000/health
```

Create a Markdown briefing from configured source URLs:

```bash
curl -X POST http://localhost:8000/briefings \
  -H "Content-Type: application/json" \
  -d '{"title":"Morning Ops","output_format":"markdown"}'
```

Create a JSON briefing from explicit URLs:

```bash
curl -X POST http://localhost:8000/briefings \
  -H "Content-Type: application/json" \
  -d '{
    "chainlog_events_url":"https://chainlog.example.com/events",
    "public_ops_status_url":"https://status.example.com/api/status",
    "edgepower_events_url":"https://edgepower.example.com/events",
    "output_format":"json"
  }'
```

Post to Chainlog and Discord when configured:

```bash
curl -X POST http://localhost:8000/briefings \
  -H "Content-Type: application/json" \
  -d '{"post_chainlog":true,"send_discord":true}'
```

## CLI

```bash
ops-briefing-ai brief --file examples/sample-events.json
ops-briefing-ai brief --file examples/sample-events.json --output-format json
ops-briefing-ai brief --chainlog-url https://chainlog.example.com/events --use-llm
```

Write output to a file:

```bash
ops-briefing-ai brief --file examples/sample-events.json --output briefing.md
```

## Docker

```bash
docker build -t ops-briefing-ai .
docker run --rm -p 8000:8000 \
  -e CHAINLOG_EVENTS_URL=https://chainlog.example.com/events \
  ops-briefing-ai
```

## Deployment Examples

Generic container platform:

```bash
docker build -t registry.example.com/ops-briefing-ai:0.1.0 .
docker push registry.example.com/ops-briefing-ai:0.1.0
```

Fly.io style:

```bash
fly launch --dockerfile Dockerfile --name ops-briefing-ai
fly secrets set CHAINLOG_EVENTS_URL=https://chainlog.example.com/events
fly deploy
```

Render/Railway style:

- Build command: `pip install .`
- Start command: `uvicorn ops_briefing_ai.service:app --host 0.0.0.0 --port $PORT`
- Configure environment variables in the provider dashboard.

## Input Shape

The parser accepts arrays or common envelopes like `events`, `items`, `data`, `results`, `monitors`, `jobs`, and `changes`.

Useful fields include:

```json
{
  "type": "incident",
  "severity": "critical",
  "service": "edge-router",
  "title": "P0 outage on edge-router",
  "status": "degraded",
  "timestamp": "2026-06-18T06:30:00Z"
}
```

## Test

```bash
pytest
```

## Safety

This project only reads JSON over HTTP or from explicitly supplied local files, renders summaries, and optionally posts HTTP payloads to configured endpoints. It does not execute shell commands, inspect unrelated files, scrape secrets, or print configured credentials.

