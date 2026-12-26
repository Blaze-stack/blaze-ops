import json
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator


APP_NAME = "edgepower-marketplace"
DEFAULT_DB_PATH = "edgepower_marketplace.db"
BLOCKED_JOB_KEYS = {"command", "cmd", "shell", "script", "private_key", "seed_phrase", "password"}
BLOCKED_JOB_VALUES = {"mine", "mining", "crypto_payment", "payment_custody", "credential_capture"}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_db_path() -> str:
    return os.getenv("EDGEPOWER_MARKETPLACE_DB", DEFAULT_DB_PATH)


def get_coordinator_url() -> Optional[str]:
    value = os.getenv("EDGEPOWER_COORDINATOR_URL")
    return value.rstrip("/") if value else None


def connect_db() -> sqlite3.Connection:
    db_path = get_db_path()
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS offers (
                id TEXT PRIMARY KEY,
                node_id TEXT NOT NULL,
                capabilities TEXT NOT NULL,
                max_runtime INTEGER NOT NULL,
                price_hint REAL,
                credit_hint TEXT,
                public_key TEXT NOT NULL,
                signature TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS job_requests (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                payload TEXT NOT NULL,
                max_runtime INTEGER NOT NULL,
                requirements TEXT NOT NULL,
                requester TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS matches (
                id TEXT PRIMARY KEY,
                offer_id TEXT NOT NULL,
                job_request_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                requester TEXT NOT NULL,
                audit TEXT NOT NULL,
                status TEXT NOT NULL,
                coordinator_url TEXT,
                coordinator_response TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(offer_id, job_request_id),
                FOREIGN KEY (offer_id) REFERENCES offers(id),
                FOREIGN KEY (job_request_id) REFERENCES job_requests(id)
            );
            """
        )


class OfferCreate(BaseModel):
    capabilities: List[str] = Field(..., min_length=1)
    max_runtime: int = Field(..., gt=0, description="Maximum runtime in seconds")
    price_hint: Optional[float] = Field(None, ge=0)
    credit_hint: Optional[str] = None
    public_key: str = Field(..., min_length=16)
    signature: Optional[str] = None

    @field_validator("capabilities")
    @classmethod
    def capability_values_are_plain_labels(cls, values: List[str]) -> List[str]:
        cleaned_values = []
        for value in values:
            cleaned = value.strip().lower()
            if not cleaned:
                raise ValueError("capabilities cannot contain empty labels")
            if cleaned in BLOCKED_JOB_VALUES:
                raise ValueError(f"capability is not allowed: {cleaned}")
            cleaned_values.append(cleaned)
        return cleaned_values

    @model_validator(mode="after")
    def include_market_hint(self) -> "OfferCreate":
        if self.price_hint is None and not self.credit_hint:
            raise ValueError("include price_hint or credit_hint")
        return self


class Offer(BaseModel):
    id: str
    node_id: str
    capabilities: List[str]
    max_runtime: int
    price_hint: Optional[float]
    credit_hint: Optional[str]
    public_key: str
    signature: Optional[str]
    created_at: str


class JobRequestCreate(BaseModel):
    kind: str = Field(..., min_length=1, max_length=80)
    payload: Dict[str, Any] = Field(default_factory=dict)
    max_runtime: int = Field(..., gt=0, description="Requested runtime in seconds")
    requirements: Dict[str, Any] = Field(default_factory=dict)
    requester: str = Field(..., min_length=1, max_length=120)

    @field_validator("kind")
    @classmethod
    def kind_must_be_safe(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("kind cannot be empty")
        if cleaned in BLOCKED_JOB_VALUES:
            raise ValueError(f"job kind is not allowed: {cleaned}")
        return cleaned

    @model_validator(mode="after")
    def reject_dangerous_payloads(self) -> "JobRequestCreate":
        scan_for_blocked_content({"payload": self.payload, "requirements": self.requirements})
        return self


class JobRequest(BaseModel):
    id: str
    kind: str
    payload: Dict[str, Any]
    max_runtime: int
    requirements: Dict[str, Any]
    requester: str
    created_at: str


class MatchCreate(BaseModel):
    offer_id: Optional[str] = None
    job_request_id: Optional[str] = None
    forward_to_coordinator: bool = True


class MatchRecord(BaseModel):
    id: str
    offer_id: str
    job_request_id: str
    node_id: str
    requester: str
    audit: Dict[str, Any]
    status: str
    coordinator_url: Optional[str]
    coordinator_response: Optional[Dict[str, Any]]
    created_at: str


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="EdgePower Marketplace",
    version="0.1.0",
    description="Registry API for EdgePower capacity offers and job requests. No payments, mining, or command execution.",
    lifespan=lifespan,
)


@app.get("/health")
def health() -> Dict[str, Any]:
    init_db()
    with connect_db() as conn:
        conn.execute("SELECT 1").fetchone()
    return {
        "status": "ok",
        "service": APP_NAME,
        "sqlite": "ok",
        "coordinator_configured": get_coordinator_url() is not None,
    }


@app.post("/nodes/{node_id}/offers", response_model=Offer, status_code=201)
def create_offer(node_id: str, offer: OfferCreate) -> Offer:
    init_db()
    record = {
        "id": str(uuid.uuid4()),
        "node_id": node_id,
        "capabilities": offer.capabilities,
        "max_runtime": offer.max_runtime,
        "price_hint": offer.price_hint,
        "credit_hint": offer.credit_hint,
        "public_key": offer.public_key,
        "signature": offer.signature,
        "created_at": now_iso(),
    }
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO offers (
                id, node_id, capabilities, max_runtime, price_hint,
                credit_hint, public_key, signature, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record["node_id"],
                json.dumps(record["capabilities"]),
                record["max_runtime"],
                record["price_hint"],
                record["credit_hint"],
                record["public_key"],
                record["signature"],
                record["created_at"],
            ),
        )
    return Offer(**record)


@app.get("/offers", response_model=List[Offer])
def list_offers(node_id: Optional[str] = Query(None)) -> List[Offer]:
    init_db()
    sql = "SELECT * FROM offers"
    params: List[Any] = []
    if node_id:
        sql += " WHERE node_id = ?"
        params.append(node_id)
    sql += " ORDER BY created_at DESC"
    with connect_db() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [offer_from_row(row) for row in rows]


@app.post("/job-requests", response_model=JobRequest, status_code=201)
def create_job_request(job_request: JobRequestCreate) -> JobRequest:
    init_db()
    record = {
        "id": str(uuid.uuid4()),
        "kind": job_request.kind,
        "payload": job_request.payload,
        "max_runtime": job_request.max_runtime,
        "requirements": normalize_requirements(job_request.requirements),
        "requester": job_request.requester,
        "created_at": now_iso(),
    }
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO job_requests (
                id, kind, payload, max_runtime, requirements, requester, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record["kind"],
                json.dumps(record["payload"], sort_keys=True),
                record["max_runtime"],
                json.dumps(record["requirements"], sort_keys=True),
                record["requester"],
                record["created_at"],
            ),
        )
    return JobRequest(**record)


@app.get("/job-requests", response_model=List[JobRequest])
def list_job_requests(requester: Optional[str] = Query(None)) -> List[JobRequest]:
    init_db()
    sql = "SELECT * FROM job_requests"
    params: List[Any] = []
    if requester:
        sql += " WHERE requester = ?"
        params.append(requester)
    sql += " ORDER BY created_at DESC"
    with connect_db() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [job_request_from_row(row) for row in rows]


@app.post("/matches", response_model=List[MatchRecord], status_code=201)
async def create_matches(match_request: MatchCreate) -> List[MatchRecord]:
    init_db()
    offers = load_offers(match_request.offer_id)
    job_requests = load_job_requests(match_request.job_request_id)
    created_matches: List[MatchRecord] = []

    for offer in offers:
        for job_request in job_requests:
            compatible, audit = build_audit(offer, job_request)
            if not compatible or match_exists(offer.id, job_request.id):
                continue
            created_matches.append(await persist_match(offer, job_request, audit, match_request.forward_to_coordinator))

    return created_matches


@app.get("/matches", response_model=List[MatchRecord])
def list_matches() -> List[MatchRecord]:
    init_db()
    with connect_db() as conn:
        rows = conn.execute("SELECT * FROM matches ORDER BY created_at DESC").fetchall()
    return [match_from_row(row) for row in rows]


def scan_for_blocked_content(value: Any) -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            key_string = str(key).strip().lower()
            if key_string in BLOCKED_JOB_KEYS:
                raise ValueError(f"blocked field is not allowed: {key_string}")
            scan_for_blocked_content(nested)
    elif isinstance(value, list):
        for nested in value:
            scan_for_blocked_content(nested)
    elif isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in BLOCKED_JOB_VALUES:
            raise ValueError(f"blocked value is not allowed: {lowered}")


def normalize_requirements(requirements: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(requirements)
    capabilities = normalized.get("capabilities", [])
    if isinstance(capabilities, str):
        capabilities = [capabilities]
    normalized["capabilities"] = [str(capability).strip().lower() for capability in capabilities if str(capability).strip()]
    return normalized


def offer_from_row(row: sqlite3.Row) -> Offer:
    return Offer(
        id=row["id"],
        node_id=row["node_id"],
        capabilities=json.loads(row["capabilities"]),
        max_runtime=row["max_runtime"],
        price_hint=row["price_hint"],
        credit_hint=row["credit_hint"],
        public_key=row["public_key"],
        signature=row["signature"],
        created_at=row["created_at"],
    )


def job_request_from_row(row: sqlite3.Row) -> JobRequest:
    return JobRequest(
        id=row["id"],
        kind=row["kind"],
        payload=json.loads(row["payload"]),
        max_runtime=row["max_runtime"],
        requirements=json.loads(row["requirements"]),
        requester=row["requester"],
        created_at=row["created_at"],
    )


def match_from_row(row: sqlite3.Row) -> MatchRecord:
    coordinator_response = row["coordinator_response"]
    return MatchRecord(
        id=row["id"],
        offer_id=row["offer_id"],
        job_request_id=row["job_request_id"],
        node_id=row["node_id"],
        requester=row["requester"],
        audit=json.loads(row["audit"]),
        status=row["status"],
        coordinator_url=row["coordinator_url"],
        coordinator_response=json.loads(coordinator_response) if coordinator_response else None,
        created_at=row["created_at"],
    )


def load_offers(offer_id: Optional[str]) -> List[Offer]:
    sql = "SELECT * FROM offers"
    params: List[Any] = []
    if offer_id:
        sql += " WHERE id = ?"
        params.append(offer_id)
    with connect_db() as conn:
        rows = conn.execute(sql, params).fetchall()
    if offer_id and not rows:
        raise HTTPException(status_code=404, detail="offer not found")
    return [offer_from_row(row) for row in rows]


def load_job_requests(job_request_id: Optional[str]) -> List[JobRequest]:
    sql = "SELECT * FROM job_requests"
    params: List[Any] = []
    if job_request_id:
        sql += " WHERE id = ?"
        params.append(job_request_id)
    with connect_db() as conn:
        rows = conn.execute(sql, params).fetchall()
    if job_request_id and not rows:
        raise HTTPException(status_code=404, detail="job request not found")
    return [job_request_from_row(row) for row in rows]


def match_exists(offer_id: str, job_request_id: str) -> bool:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM matches WHERE offer_id = ? AND job_request_id = ?",
            (offer_id, job_request_id),
        ).fetchone()
    return row is not None


def build_audit(offer: Offer, job_request: JobRequest) -> tuple[bool, Dict[str, Any]]:
    required_capabilities = set(job_request.requirements.get("capabilities", []))
    offer_capabilities = set(offer.capabilities)
    missing = sorted(required_capabilities - offer_capabilities)
    runtime_ok = job_request.max_runtime <= offer.max_runtime
    compatible = not missing and runtime_ok
    return compatible, {
        "compatible": compatible,
        "checked_at": now_iso(),
        "offer": {
            "id": offer.id,
            "node_id": offer.node_id,
            "capabilities": offer.capabilities,
            "max_runtime": offer.max_runtime,
        },
        "job_request": {
            "id": job_request.id,
            "kind": job_request.kind,
            "max_runtime": job_request.max_runtime,
            "requirements": job_request.requirements,
        },
        "checks": {
            "runtime": {
                "passed": runtime_ok,
                "requested": job_request.max_runtime,
                "offered": offer.max_runtime,
            },
            "capabilities": {
                "passed": not missing,
                "required": sorted(required_capabilities),
                "offered": sorted(offer_capabilities),
                "missing": missing,
            },
        },
    }


async def persist_match(
    offer: Offer,
    job_request: JobRequest,
    audit: Dict[str, Any],
    forward_to_coordinator: bool,
) -> MatchRecord:
    coordinator_url = get_coordinator_url()
    coordinator_response: Optional[Dict[str, Any]] = None
    status = "matched"
    if coordinator_url and forward_to_coordinator:
        coordinator_response = await forward_match_to_coordinator(coordinator_url, offer, job_request, audit)
        status = "forwarded"

    record = MatchRecord(
        id=str(uuid.uuid4()),
        offer_id=offer.id,
        job_request_id=job_request.id,
        node_id=offer.node_id,
        requester=job_request.requester,
        audit=audit,
        status=status,
        coordinator_url=coordinator_url if forward_to_coordinator else None,
        coordinator_response=coordinator_response,
        created_at=now_iso(),
    )

    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO matches (
                id, offer_id, job_request_id, node_id, requester, audit,
                status, coordinator_url, coordinator_response, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.id,
                record.offer_id,
                record.job_request_id,
                record.node_id,
                record.requester,
                json.dumps(record.audit, sort_keys=True),
                record.status,
                record.coordinator_url,
                json.dumps(record.coordinator_response, sort_keys=True) if record.coordinator_response else None,
                record.created_at,
            ),
        )
    return record


async def forward_match_to_coordinator(
    coordinator_url: str,
    offer: Offer,
    job_request: JobRequest,
    audit: Dict[str, Any],
) -> Dict[str, Any]:
    payload = {
        "offer_id": offer.id,
        "job_request_id": job_request.id,
        "node_id": offer.node_id,
        "requester": job_request.requester,
        "kind": job_request.kind,
        "payload": job_request.payload,
        "audit": audit,
    }
    async with httpx.AsyncClient(timeout=5) as client:
        response = await client.post(f"{coordinator_url}/jobs", json=payload)
        response.raise_for_status()
        try:
            return response.json()
        except ValueError:
            return {"status_code": response.status_code, "body": response.text}
