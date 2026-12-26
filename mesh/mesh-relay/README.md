# Mesh Relay

Mesh Relay is a small deployable decentralized-communication relay service for small groups and public channels. It provides HTTP posting and reading, WebSocket room broadcasts, and append-only SQLite logs with per-room hash-chain verification.

## Features

- `GET /health`
- `POST /rooms/{room}/messages`
- `GET /rooms/{room}/messages`
- `GET /rooms/{room}/verify`
- `WS /rooms/{room}/ws`
- SQLite storage with `sequence`, `timestamp`, `room`, `sender`, `content`, `content_hash`, and `previous_hash`
- Optional shared-secret write gate via `MESH_RELAY_POST_SHARED_SECRET`
- Public reads by default

## Quickstart

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

The service starts at `http://localhost:8000`.

## Configuration

Environment variables:

- `MESH_RELAY_DATABASE_URL`: SQLite URL. Defaults to `sqlite:///./mesh-relay.db`.
- `MESH_RELAY_POST_SHARED_SECRET`: Optional shared secret required only for `POST /rooms/{room}/messages`.

When a post secret is configured, provide either:

```bash
curl -H "Authorization: Bearer change-me" ...
```

or:

```bash
curl -H "X-Mesh-Relay-Secret: change-me" ...
```

## HTTP Demo

```bash
curl http://localhost:8000/health

curl -X POST http://localhost:8000/rooms/general/messages \
  -H "Content-Type: application/json" \
  -d '{"sender":"alice","content":"hello mesh"}'

curl http://localhost:8000/rooms/general/messages

curl http://localhost:8000/rooms/general/verify
```

## WebSocket Demo

In one terminal, listen for room broadcasts:

```bash
npx wscat -c ws://localhost:8000/rooms/general/ws
```

In another terminal, post a message:

```bash
curl -X POST http://localhost:8000/rooms/general/messages \
  -H "Content-Type: application/json" \
  -d '{"sender":"bob","content":"broadcast test"}'
```

The WebSocket client receives a JSON payload containing the message.

## Docker

```bash
docker build -t mesh-relay .
docker run --rm -p 8000:8000 -v mesh-relay-data:/data mesh-relay
```

With write protection:

```bash
docker run --rm -p 8000:8000 \
  -e MESH_RELAY_POST_SHARED_SECRET=change-me \
  -v mesh-relay-data:/data \
  mesh-relay
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Safety

Mesh Relay does not include tracking, credential capture, spam tooling, malware behavior, or third-party analytics. It stores only the messages explicitly posted to a room.
