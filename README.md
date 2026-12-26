# blaze-ops

Consolidated monorepo of the Chainlog, EdgePower, Mesh, Ops, Market, and repo-tooling projects that previously lived in separate `Blaze-stack` repositories. Each project keeps its original layout under `<category>/<original-repo-name>/`, so its own README still applies.

## chainlog/ — Chainlog transparency-log services and tools

- [`chainlog/chainlog-server`](chainlog/chainlog-server/) — FastAPI + SQLite public transparency log with hash-chained events
- [`chainlog/chainlog-python-sdk`](chainlog/chainlog-python-sdk/) — stdlib Python SDK and CLI for Chainlog events
- [`chainlog/chainlog-search-api`](chainlog/chainlog-search-api/) — FastAPI + SQLite mirror/search service for Chainlog events
- [`chainlog/chainlog-webhook-relay`](chainlog/chainlog-webhook-relay/) — webhook relay that verifies webhooks and appends events to Chainlog
- [`chainlog/chainlog-webhook-lab`](chainlog/chainlog-webhook-lab/) — CLI for validating, redacting, signing, sending, and replaying webhook fixtures
- [`chainlog/chainlog-anchor`](chainlog/chainlog-anchor/) — signed Chainlog head anchoring and verification CLI
- [`chainlog/chainlog-pages-publisher`](chainlog/chainlog-pages-publisher/) — static GitHub Pages publisher for Chainlog events
- [`chainlog/chainlog-github-action`](chainlog/chainlog-github-action/) — GitHub Action for publishing workflow evidence to Chainlog
- [`chainlog/chainlog-alert-router`](chainlog/chainlog-alert-router/) — rule engine routing deduped alerts to Discord or Chainlog
- [`chainlog/chainlog-monitor-agent`](chainlog/chainlog-monitor-agent/) — uptime and synthetic monitoring agent
- [`chainlog/chainlog-redactor-agent`](chainlog/chainlog-redactor-agent/) — log tailer that redacts secrets before publishing
- [`chainlog/chainlog-backup-archiver`](chainlog/chainlog-backup-archiver/) — archives Chainlog feeds into signed snapshots
- [`chainlog/proofpack-chainlog`](chainlog/proofpack-chainlog/) — file/folder proof notarization CLI with signed manifests

## edgepower/ — distributed edge-compute marketplace

- [`edgepower/edgepower-coordinator`](edgepower/edgepower-coordinator/) — FastAPI + SQLite coordinator for allowlisted compute jobs
- [`edgepower/edgepower-cli`](edgepower/edgepower-cli/) — operator CLI for the coordinator
- [`edgepower/edgepower-admin-ui`](edgepower/edgepower-admin-ui/) — browser admin UI for coordinator nodes, jobs, and audit events
- [`edgepower/edgepower-marketplace`](edgepower/edgepower-marketplace/) — marketplace registry for capacity offers, job requests, and matches
- [`edgepower/edgepower-task-pack`](edgepower/edgepower-task-pack/) — allowlisted task handlers and schemas for workers
- [`edgepower/edgepower-docker-worker`](edgepower/edgepower-docker-worker/) — deny-by-default Docker execution adapter
- [`edgepower/edgepower-capacity-oracle`](edgepower/edgepower-capacity-oracle/) — capacity scoring with SQLite history and Chainlog outputs
- [`edgepower/edgepower-job-profiler`](edgepower/edgepower-job-profiler/) — local profilers and policy checks for task definitions

## mesh/ — Mesh Relay messaging

- [`mesh/mesh-relay`](mesh/mesh-relay/) — FastAPI + SQLite HTTP/WebSocket relay with per-room hash-chained logs
- [`mesh/mesh-relay-client`](mesh/mesh-relay-client/) — CLI client for Mesh Relay rooms
- [`mesh/mesh-room-bridge`](mesh/mesh-room-bridge/) — bridges room activity into Chainlog, Discord, and JSONL
- [`mesh/chainmesh-tui`](mesh/chainmesh-tui/) — terminal dashboard for Chainlog and Mesh Relay

## ops/ — operations, status, and deployment

- [`ops/blaze-ops-stack`](ops/blaze-ops-stack/) — Docker Compose deployment companion for the stack
- [`ops/public-ops-status`](ops/public-ops-status/) — status page and API for public tools and HTTP endpoints
- [`ops/public-status-widgets`](ops/public-status-widgets/) — embeddable status widgets and badges
- [`ops/ops-briefing-ai`](ops/ops-briefing-ai/) — ops briefing service and CLI
- [`ops/ops-discord-control-bot`](ops/ops-discord-control-bot/) — Discord ops bot for stack controls
- [`ops/discord-ops-brief-bot`](ops/discord-ops-brief-bot/) — Discord bot for operations briefings
- [`ops/machine-fleet-agent`](ops/machine-fleet-agent/) — machine health agent publishing public-safe telemetry

## tools/ — repository tooling

- [`tools/repo-pulse-chainlog`](tools/repo-pulse-chainlog/) — read-only GitHub repository fleet pulse CLI
- [`tools/blaze-repo-dashboard`](tools/blaze-repo-dashboard/) — static dashboard generator for repository exports

## market/ — market data and paper trading

- [`market/market-data-chain`](market/market-data-chain/) — market data logger and alert service
- [`market/market-sentinel-bot`](market/market-sentinel-bot/) — market alert and paper-trading bot
