# Blaze Ops Stack

Deployment companion for the Blaze-stack public operations tools.

This repo helps you clone the service repos, render a Docker Compose file, and run a practical local or VPS stack:

- Chainlog Server
- Chainlog Webhook Relay
- EdgePower Coordinator
- Mesh Relay
- Public Ops Status

It is intentionally boring operational glue: clear env files, repeatable scripts, and generated Compose output that points at real services.

## Quickstart

```powershell
Copy-Item .env.example .env
python .\tools\render_compose.py --manifest .\stack-manifest.json --output .\docker-compose.generated.yml
.\scripts\bootstrap.ps1
docker compose -f .\docker-compose.generated.yml up --build
```

Linux/macOS:

```sh
cp .env.example .env
python3 tools/render_compose.py --manifest stack-manifest.json --output docker-compose.generated.yml
./scripts/bootstrap.sh
docker compose -f docker-compose.generated.yml up --build
```

## Services

| Service | Default URL | Purpose |
| --- | --- | --- |
| `chainlog-server` | `http://localhost:8000` | Public hash-chained event log |
| `chainlog-webhook-relay` | `http://localhost:8001` | Signed webhook intake to Chainlog |
| `edgepower-coordinator` | `http://localhost:8002` | Safe distributed job coordinator |
| `mesh-relay` | `http://localhost:8003` | HTTP/WebSocket message relay with per-room chains |
| `public-ops-status` | `http://localhost:8004` | Status page and monitor API |

## Configuration

Edit `.env` before deployment. The defaults are meant for local development.

Important values:

- `RELAY_SECRET`: optional generic webhook shared secret.
- `GITHUB_WEBHOOK_SECRET`: optional GitHub webhook HMAC secret.
- `PUBLIC_OPS_MONITORS_JSON`: monitors shown by Public Ops Status.

Do not commit real secrets. `.env` is ignored.

## Rendered Compose

`docker-compose.generated.yml` is generated from `stack-manifest.json` so the service list is easy to audit. Regenerate after editing the manifest:

```powershell
python .\tools\render_compose.py --manifest .\stack-manifest.json --output .\docker-compose.generated.yml
```

## Bootstrap Scripts

The bootstrap scripts clone or update service repos under `vendor/`:

```powershell
.\scripts\bootstrap.ps1
```

```sh
./scripts/bootstrap.sh
```

Then run:

```powershell
docker compose -f .\docker-compose.generated.yml up --build
```

## Health Checks

After startup:

```powershell
curl.exe http://localhost:8000/health
curl.exe http://localhost:8002/health
curl.exe http://localhost:8003/health
curl.exe http://localhost:8004/api/status
```

## Tests

```powershell
python -m unittest discover -s tests
```

The tests validate the manifest and generated Compose content without requiring Docker.
