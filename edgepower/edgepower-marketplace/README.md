# EdgePower Marketplace

Deployable FastAPI marketplace and registry for EdgePower capacity offers and job requests.

This v1 service records node capacity offers, records requester job requests, creates auditable compatibility matches, and can optionally forward matched jobs to an EdgePower coordinator. It does not implement money movement, crypto payments, mining, arbitrary command execution, payment custody, or credential capture.

## Run Locally

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `EDGEPOWER_MARKETPLACE_DB` | `edgepower_marketplace.db` | SQLite database path. |
| `EDGEPOWER_COORDINATOR_URL` | unset | Optional coordinator base URL. When set, `POST /matches` forwards matched jobs to `{EDGEPOWER_COORDINATOR_URL}/jobs`. |

## API Examples

Health:

```bash
curl http://127.0.0.1:8000/health
```

Create a node offer:

```bash
curl -X POST http://127.0.0.1:8000/nodes/node-001/offers \
  -H "Content-Type: application/json" \
  -d '{
    "capabilities": ["cpu", "python-sandbox"],
    "max_runtime": 900,
    "credit_hint": "10 credits per job",
    "public_key": "edgepower-node-public-key-001",
    "signature": "optional-detached-signature"
  }'
```

List offers:

```bash
curl http://127.0.0.1:8000/offers
```

Create a job request:

```bash
curl -X POST http://127.0.0.1:8000/job-requests \
  -H "Content-Type: application/json" \
  -d '{
    "kind": "batch-inference",
    "payload": {"model": "small-cpu-model", "input_ref": "s3://example/input.jsonl"},
    "max_runtime": 600,
    "requirements": {"capabilities": ["cpu"]},
    "requester": "team-edge"
  }'
```

List job requests:

```bash
curl http://127.0.0.1:8000/job-requests
```

Create compatible matches:

```bash
curl -X POST http://127.0.0.1:8000/matches \
  -H "Content-Type: application/json" \
  -d '{}'
```

Create a match for a specific offer and request:

```bash
curl -X POST http://127.0.0.1:8000/matches \
  -H "Content-Type: application/json" \
  -d '{
    "offer_id": "offer-uuid",
    "job_request_id": "job-request-uuid",
    "forward_to_coordinator": true
  }'
```

List matches:

```bash
curl http://127.0.0.1:8000/matches
```

## Matching Rules

An offer and job request are compatible when:

- The requested runtime is less than or equal to the offer `max_runtime`.
- Every requested capability in `requirements.capabilities` is present in the offer capabilities.

Each match stores an audit object with the checked offer, checked request, runtime result, capability result, and timestamp.

## Safety Boundaries

- No arbitrary command execution API is exposed.
- Job payloads are stored as data and are never executed by this service.
- Obvious command, credential, mining, and custody fields are rejected at request validation.
- No payment custody, crypto wallet handling, or money movement is implemented.
- The optional coordinator integration only forwards a match payload over HTTP when `EDGEPOWER_COORDINATOR_URL` is configured.

## Test

```powershell
.\.venv\Scripts\python -m pytest
```

## Docker

```bash
docker build -t edgepower-marketplace .
docker run --rm -p 8000:8000 -v edgepower-marketplace-data:/data edgepower-marketplace
```
