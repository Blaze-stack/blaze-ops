# Public Chainlog Server

A production-shaped FastAPI service for appending public events to a verifiable hash chain.

Each event receives:

- a monotonic sequence number
- a UTC timestamp
- the previous event hash
- a SHA-256 hash computed from canonical JSON event content

This is meant to be a simple public transparency log. It detects chain tampering, but it does not replace database backups, access control, or external anchoring.

## Quickstart

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
uvicorn chainlog_server.main:app --reload
```

The service requires Python 3.9 or newer and will listen at `http://127.0.0.1:8000`.

By default, SQLite data is stored at `./data/chainlog.sqlite3`. Override it with:

```powershell
$env:CHAINLOG_DB_PATH="C:\path\to\chainlog.sqlite3"
uvicorn chainlog_server.main:app --host 0.0.0.0 --port 8000
```

## API

### Health

```bash
curl http://127.0.0.1:8000/health
```

Example response:

```json
{
  "status": "ok",
  "storage": "sqlite",
  "database": "data/chainlog.sqlite3"
}
```

### Append an event

```bash
curl -X POST http://127.0.0.1:8000/events \
  -H "Content-Type: application/json" \
  -d '{
    "kind": "deployment",
    "message": "Published Public Chainlog server v0.1.0",
    "actor": "release-bot",
    "metadata": {
      "environment": "prod",
      "commit": "abc123"
    }
  }'
```

Example response:

```json
{
  "sequence": 1,
  "timestamp": "2026-06-18T16:20:04.123Z",
  "kind": "deployment",
  "message": "Published Public Chainlog server v0.1.0",
  "actor": "release-bot",
  "metadata": {
    "commit": "abc123",
    "environment": "prod"
  },
  "previous_hash": null,
  "hash": "3f8d..."
}
```

### Read recent events

```bash
curl "http://127.0.0.1:8000/events?limit=25"
```

Events are returned newest first.

### Verify the chain

```bash
curl http://127.0.0.1:8000/verify
```

Example healthy response:

```json
{
  "ok": true,
  "event_count": 12,
  "broken_sequence": null,
  "reason": null,
  "head_hash": "8ad4..."
}
```

If the stored chain is broken, `ok` is `false` and `broken_sequence` points to the first sequence where verification failed.

## Docker

Build:

```bash
docker build -t chainlog-server .
```

Run with a named Docker volume:

```bash
docker run --rm -p 8000:8000 -v chainlog-data:/data chainlog-server
```

Then open `http://127.0.0.1:8000/docs` or call the API with `curl`.

## Configuration

Environment variables:

| Name | Default | Description |
| --- | --- | --- |
| `CHAINLOG_DB_PATH` | `./data/chainlog.sqlite3` | SQLite database path. In Docker this defaults to `/data/chainlog.sqlite3`. |

## Safety and Deployment Notes

- This service intentionally has no auth yet. Public deployments should put it behind authentication, authorization, rate limits, TLS, request body limits, monitoring, and abuse protection.
- The API stores public event data. Do not send secrets, credentials, private tokens, or personal data that should not be published.
- The hash chain detects edits, deletes, sequence gaps, and previous-hash mismatches during verification. It cannot stop someone with database write access from deleting the whole database or replacing it with another valid chain.
- For stronger public integrity, periodically anchor the `head_hash` in an external trusted location.
- This project does not include tracking, credential capture, malware behavior, or arbitrary code execution.

## Tests

```powershell
python -m pytest
```
