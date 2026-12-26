# Chainlog Webhook Relay

A small deployable FastAPI service that receives authenticated webhooks, normalizes them, and appends events to a Chainlog server with `POST /events`.

## Endpoints

- `GET /health`
- `POST /webhooks/generic`
- `POST /webhooks/github`

## Configuration

Set these environment variables in your runtime:

| Variable | Required | Purpose |
| --- | --- | --- |
| `CHAINLOG_URL` | Yes | Base URL for the Chainlog server, for example `https://chainlog.example.com`. |
| `RELAY_SECRET` | No | If set, `/webhooks/generic` requires `X-Relay-Secret` to match this value. |
| `GITHUB_WEBHOOK_SECRET` | No | If set, `/webhooks/github` verifies `X-Hub-Signature-256`. |
| `CHAINLOG_TIMEOUT_SECONDS` | No | HTTP timeout for Chainlog requests. Defaults to `5`. |
| `CHAINLOG_RETRIES` | No | Lightweight retry count after the first Chainlog attempt. Defaults to `1`. |

Secrets are only compared in memory. The service does not print, persist, or return configured secret values.

## Local Development

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
$env:CHAINLOG_URL = "https://chainlog.example.com"
uvicorn chainlog_webhook_relay.main:app --reload
```

Run tests:

```powershell
pytest
```

## Docker

```powershell
docker build -t chainlog-webhook-relay .
docker run --rm -p 8000:8000 `
  -e CHAINLOG_URL="https://chainlog.example.com" `
  -e RELAY_SECRET="replace-with-secret" `
  -e GITHUB_WEBHOOK_SECRET="replace-with-github-secret" `
  chainlog-webhook-relay
```

## curl Examples

Health check:

```bash
curl http://localhost:8000/health
```

Generic webhook with a shared relay secret:

```bash
curl -X POST http://localhost:8000/webhooks/generic \
  -H 'Content-Type: application/json' \
  -H 'X-Relay-Secret: replace-with-secret' \
  -d '{"event_type":"deploy","action":"completed","service":"api"}'
```

GitHub webhook signatures use HMAC SHA-256 over the raw request body with the `GITHUB_WEBHOOK_SECRET` value and must be sent as `sha256=<hex digest>` in `X-Hub-Signature-256`.

```bash
payload='{"action":"opened","repository":{"full_name":"acme/chainlog"},"sender":{"login":"octocat"}}'
signature='sha256=<computed-hmac-sha256>'

curl -X POST http://localhost:8000/webhooks/github \
  -H 'Content-Type: application/json' \
  -H 'X-GitHub-Event: pull_request' \
  -H 'X-GitHub-Delivery: delivery-123' \
  -H "X-Hub-Signature-256: $signature" \
  -d "$payload"
```

## Chainlog Event Shape

The relay posts normalized events to `POST {CHAINLOG_URL}/events`:

```json
{
  "source": "github",
  "event_type": "pull_request",
  "action": "opened",
  "summary": "github pull_request opened on acme/chainlog",
  "metadata": {
    "delivery_id": "delivery-123",
    "repository": {
      "id": 123,
      "name": "chainlog",
      "full_name": "acme/chainlog",
      "html_url": "https://github.com/acme/chainlog",
      "default_branch": "main",
      "private": false
    },
    "sender": {
      "id": 456,
      "login": "octocat",
      "html_url": "https://github.com/octocat",
      "type": "User"
    }
  },
  "payload": {}
}
```

If Chainlog is unavailable or rejects the event after retry, the relay returns `502` with a clear failure message.
