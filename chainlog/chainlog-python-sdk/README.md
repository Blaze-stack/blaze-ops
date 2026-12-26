# Chainlog Python SDK

`chainlog-python-sdk` is a tiny stdlib-only client for apps that need to write public-safe events into a Chainlog server, fetch event feeds, and verify hash-link continuity locally.

It is meant to be the reusable glue for the Blaze-stack Chainlog ecosystem: GitHub Actions, Discord bots, webhook relays, monitoring agents, EdgePower workers, proof packs, and status publishers can all share one small client instead of copying HTTP code.

## Features

- Append events to `POST /events` with optional bearer auth.
- Fetch recent events from `GET /events`.
- Call `GET /health` and `GET /verify` when the server exposes them.
- Verify local `hash` plus `prev_hash` / `previous_hash` chains in either chronological or newest-first feeds.
- Hash files into public artifact metadata with path, size, and SHA-256.
- CLI for scripting and CI usage.
- No dependencies outside the Python standard library.

## Install

```powershell
python -m pip install .
```

For editable development:

```powershell
python -m pip install -e ".[test]"
```

## Python Usage

```python
from chainlog_sdk import ChainlogClient, ChainlogEvent, file_artifact

client = ChainlogClient("https://chainlog.example.com", token="REDACTED")
event = ChainlogEvent(
    kind="deploy.success",
    message="public web app deployed",
    actor="github-actions",
    metadata={"repo": "Blaze-stack/example", "environment": "production"},
    artifacts=[file_artifact("dist/manifest.json")],
)

response = client.append(event)
print(response)
```

## CLI Usage

```powershell
$env:CHAINLOG_TOKEN = "REDACTED"

chainlog-sdk append --url https://chainlog.example.com `
  --kind deploy.success `
  --message "published release" `
  --actor github-actions `
  --metadata-json '{"repo":"Blaze-stack/example"}'

chainlog-sdk events --url https://chainlog.example.com --limit 25
chainlog-sdk verify --url https://chainlog.example.com --limit 250
chainlog-sdk health --url https://chainlog.example.com
```

Use `--file path` multiple times on `append` to include artifact hashes without uploading file contents.

## Verification Model

Chainlog deployments may return events oldest-first or newest-first. The SDK checks both orientations by default. It looks for these fields:

- event hash: `hash`, `head_hash`, or `event_hash`
- previous hash: `prev_hash`, `previous_hash`, or `parent_hash`

Verification proves the fetched sequence is internally linked. It does not prove that the server returned the complete global log unless the server also exposes a trusted checkpoint, anchor, or `/verify` result.

## Safety Notes

Chainlog is intended for public transparency data. Do not publish secrets, private keys, personal tokens, private customer data, or credentials. The SDK never prints bearer tokens and only hashes file contents locally.

## Test

```powershell
python -m pytest -q
```

