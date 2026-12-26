# chainlog-anchor

`chainlog-anchor` periodically reads a Chainlog Server `/verify` endpoint, records the observed `head_hash` and event count, signs the observation, and appends it to a local JSONL anchor log. It can also POST each signed anchor to another Chainlog-compatible server.

The goal is simple: prove a Chainlog head existed at a specific UTC time without capturing credentials, printing secrets, or running arbitrary commands.

## Features

- Python CLI with `anchor once`, `anchor loop`, `verify-local`, and `generate-key`.
- Ed25519 signatures with a generated key file, or HMAC-SHA256 with a local secret.
- Local JSONL append-only anchor records.
- Anchor hash chaining through `previous_anchor_hash`.
- Optional POST forwarding to another Chainlog server.
- Local verification for signatures and anchor hash continuity.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[test]"
```

On macOS/Linux, use `source .venv/bin/activate` instead of the Windows activation command.

## Generate an Ed25519 key

```bash
chainlog-anchor generate-key --key-path ./anchor.ed25519.json --key-id public-anchor-1
```

The private key file is written with owner-only permissions where the operating system supports it. Do not commit it.

## Run one anchor

```bash
chainlog-anchor anchor once ^
  --chainlog-url http://localhost:8080 ^
  --output ./anchors.jsonl ^
  --key-path ./anchor.ed25519.json
```

The command requests `http://localhost:8080/verify`, signs the observation, and appends one JSON object to `anchors.jsonl`.

## Run continuously

```bash
chainlog-anchor anchor loop ^
  --chainlog-url http://localhost:8080 ^
  --output ./anchors.jsonl ^
  --key-path ./anchor.ed25519.json ^
  --interval 300
```

## Optional POST target

```bash
chainlog-anchor anchor once ^
  --chainlog-url http://localhost:8080 ^
  --output ./anchors.jsonl ^
  --key-path ./anchor.ed25519.json ^
  --post-url https://public-chainlog.example.com/events
```

The POST body is the signed anchor record as JSON. The tool does not attach credentials.

## HMAC mode

HMAC mode is useful for a private deployment where verifiers have the shared secret.

```bash
chainlog-anchor anchor once ^
  --chainlog-url http://localhost:8080 ^
  --output ./anchors.jsonl ^
  --hmac-secret "%CHAINLOG_ANCHOR_SECRET%" ^
  --key-id private-anchor-1
```

Verify HMAC logs with the same secret:

```bash
chainlog-anchor verify-local --input ./anchors.jsonl --hmac-secret "%CHAINLOG_ANCHOR_SECRET%"
```

## Environment variables

| Variable | Purpose |
| --- | --- |
| `CHAINLOG_URL` | Base Chainlog URL. `/verify` is appended automatically unless already present. |
| `CHAINLOG_ANCHOR_OUTPUT` | Local JSONL path. |
| `CHAINLOG_ANCHOR_KEY_PATH` | Ed25519 key JSON path. |
| `CHAINLOG_ANCHOR_SECRET` | HMAC secret. |
| `CHAINLOG_ANCHOR_KEY_ID` | HMAC key id or Ed25519 key id override. |
| `CHAINLOG_ANCHOR_INTERVAL` | Loop interval in seconds. |
| `CHAINLOG_ANCHOR_POST_URL` | Optional destination URL for signed anchor POSTs. |

CLI flags override environment variables.

## Anchor record shape

```json
{
  "version": 1,
  "source_url": "http://localhost:8080/verify",
  "observed_at": "2026-06-18T06:30:00Z",
  "event_count": 123,
  "head_hash": "abc123",
  "previous_anchor_hash": null,
  "signature_algorithm": "ed25519",
  "key_id": "public-anchor-1",
  "public_key": "base64url...",
  "signature": "base64url...",
  "anchor_hash": "sha256..."
}
```

`signature` covers the anchor payload except `signature` and `anchor_hash`. `anchor_hash` is the SHA-256 hash of the canonical signed record except `anchor_hash`, so local files can be verified as a hash chain.

## Verify local anchors

```bash
chainlog-anchor verify-local --input ./anchors.jsonl
```

For Ed25519 anchors, the public key is embedded in each record. For HMAC anchors, pass the shared secret or key path:

```bash
chainlog-anchor verify-local --input ./anchors.jsonl --hmac-secret "%CHAINLOG_ANCHOR_SECRET%"
```

## Docker

```bash
docker build -t chainlog-anchor .
docker run --rm \
  -e CHAINLOG_URL=http://host.docker.internal:8080 \
  -e CHAINLOG_ANCHOR_OUTPUT=/data/anchors.jsonl \
  -e CHAINLOG_ANCHOR_KEY_PATH=/data/anchor.ed25519.json \
  -v "%cd%/data:/data" \
  chainlog-anchor anchor loop
```

Generate the key before running the loop, or mount an existing key file into the container.

## Test

```bash
python -m pip install -e ".[test]"
python -m pytest
```

## Security notes

- Secrets are never printed by normal commands.
- The tool does not read browser cookies, credential stores, or shell history.
- The optional POST forwarder sends only the signed anchor JSON.
- There is no plugin hook or command execution feature.
