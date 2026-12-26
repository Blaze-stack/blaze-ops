# Chainlog Search API

Deployable FastAPI service that mirrors events from a Chainlog Server into local SQLite and exposes public search, timeline, export, and sync APIs.

The service stores only event data returned by Chainlog. It does not capture credentials, execute commands, or send telemetry.

## Features

- Configurable `CHAINLOG_URL`, `SQLITE_PATH`, sync interval, page count, and page limit.
- Local SQLite store with event `sequence`, `hash`, `timestamp`, `kind`, `message`, `actor`, and `metadata`.
- SQLite FTS5 search when available, automatic case-insensitive `LIKE` fallback when it is not.
- One-shot sync endpoint, public read APIs, JSONL export, and CLI worker loop for periodic mirroring.

## API

- `GET /health`
- `POST /sync`
- `GET /events?limit=100&offset=0&kind=audit`
- `GET /search?q=deploy`
- `GET /timeline`
- `GET /export.jsonl`

## Configuration

Environment variables:

| Variable | Default | Description |
| --- | --- | --- |
| `CHAINLOG_URL` | `http://localhost:8080` | Base URL for Chainlog Server. |
| `SQLITE_PATH` | `./data/chainlog-search.sqlite3` | Local SQLite database path. |
| `SYNC_INTERVAL_SECONDS` | `60` | Delay between syncs in worker mode. |
| `SYNC_MAX_PAGES` | `10` | Maximum pages fetched per sync. |
| `SYNC_PAGE_LIMIT` | `100` | Events requested per Chainlog page. |
| `HTTP_TIMEOUT_SECONDS` | `10` | Outbound Chainlog request timeout. |

Copy `.env.example` to `.env` for local development.

## Local Development

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest
uvicorn chainlog_search_api.api:app --reload
```

Run a one-shot sync:

```powershell
python -m chainlog_search_api sync
```

Run the periodic sync loop:

```powershell
python -m chainlog_search_api worker
```

## Docker

Build:

```powershell
docker build -t chainlog-search-api .
```

Run:

```powershell
docker run --rm -p 8000:8000 `
  -e CHAINLOG_URL=http://host.docker.internal:8080 `
  -e SQLITE_PATH=/data/chainlog-search.sqlite3 `
  -v chainlog-search-data:/data `
  chainlog-search-api
```

Run a worker container:

```powershell
docker run --rm `
  -e CHAINLOG_URL=http://host.docker.internal:8080 `
  -v chainlog-search-data:/data `
  chainlog-search-api python -m chainlog_search_api worker
```

## Examples

```powershell
curl.exe http://localhost:8000/health
curl.exe -X POST http://localhost:8000/sync
curl.exe "http://localhost:8000/events?limit=25"
curl.exe "http://localhost:8000/search?q=deploy"
curl.exe http://localhost:8000/timeline
curl.exe http://localhost:8000/export.jsonl
```

Expected Chainlog event payloads may be returned as a list or as an object containing `events`, `items`, or `data`. The normalizer accepts common aliases such as `seq`, `id`, `type`, `body`, `user`, and `created_at`.
