from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def isoformat_z(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


@dataclass
class CapacityOffer:
    source: str
    node_id: str
    offer_id: str = ""
    provider_id: str = ""
    region: str = "unknown"
    zone: str = ""
    status: str = "unknown"
    cpu_total: float = 0.0
    cpu_available: float = 0.0
    memory_total_gb: float = 0.0
    memory_available_gb: float = 0.0
    gpu_total: float = 0.0
    gpu_available: float = 0.0
    gpu_model: str = ""
    price_hour_usd: float | None = None
    reliability: float | None = None
    network_mbps: float | None = None
    cpu_load: float | None = None
    memory_load: float | None = None
    running_jobs: int | None = None
    max_jobs: int | None = None
    updated_at: datetime | None = None
    observed_at: datetime = field(default_factory=utc_now)
    labels: dict[str, str] = field(default_factory=dict)

    def stable_id(self) -> str:
        if self.node_id:
            return self.node_id
        if self.offer_id:
            return f"offer:{self.offer_id}"
        return f"{self.source}:unknown"

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "node_id": self.node_id,
            "offer_id": self.offer_id,
            "provider_id": self.provider_id,
            "region": self.region,
            "zone": self.zone,
            "status": self.status,
            "cpu_total": round(self.cpu_total, 4),
            "cpu_available": round(self.cpu_available, 4),
            "memory_total_gb": round(self.memory_total_gb, 4),
            "memory_available_gb": round(self.memory_available_gb, 4),
            "gpu_total": round(self.gpu_total, 4),
            "gpu_available": round(self.gpu_available, 4),
            "gpu_model": self.gpu_model,
            "price_hour_usd": self.price_hour_usd,
            "reliability": self.reliability,
            "network_mbps": self.network_mbps,
            "cpu_load": self.cpu_load,
            "memory_load": self.memory_load,
            "running_jobs": self.running_jobs,
            "max_jobs": self.max_jobs,
            "updated_at": isoformat_z(self.updated_at),
            "observed_at": isoformat_z(self.observed_at),
            "labels": dict(self.labels),
        }


@dataclass
class NodeAssessment:
    offer: CapacityOffer
    score: float
    rank: int = 0
    stale: bool = False
    overloaded: bool = False
    unavailable: bool = False
    availability_ratio: float = 0.0
    freshness_score: float = 0.0
    price_score: float = 0.0
    reasons: list[str] = field(default_factory=list)

    def flags(self) -> list[str]:
        flags: list[str] = []
        if self.stale:
            flags.append("stale")
        if self.overloaded:
            flags.append("overloaded")
        if self.unavailable:
            flags.append("unavailable")
        if not flags:
            flags.append("healthy")
        return flags

    def to_dict(self) -> dict[str, Any]:
        return {
            "offer": self.offer.to_dict(),
            "score": round(self.score, 4),
            "rank": self.rank,
            "stale": self.stale,
            "overloaded": self.overloaded,
            "unavailable": self.unavailable,
            "availability_ratio": round(self.availability_ratio, 4),
            "freshness_score": round(self.freshness_score, 4),
            "price_score": round(self.price_score, 4),
            "reasons": list(self.reasons),
        }
