from __future__ import annotations

import hashlib
import ipaddress
from collections import Counter
from datetime import datetime
from typing import Any, Iterable

from .models import NodeAssessment, isoformat_z, utc_now


EVENT_TYPE = "edgepower.capacity"
EVENT_VERSION = "1.0"


def build_capacity_event(
    assessments: Iterable[NodeAssessment],
    observed_at: datetime | None = None,
    node_id_mode: str = "hash",
    node_id_salt: str = "",
    top_n: int = 20,
) -> dict[str, Any]:
    observed = observed_at or utc_now()
    items = list(assessments)
    summary = _summary(items)
    rankings = [
        _public_assessment(item, node_id_mode=node_id_mode, salt=node_id_salt)
        for item in items[: max(top_n, 0)]
    ]
    event = {
        "type": EVENT_TYPE,
        "version": EVENT_VERSION,
        "observed_at": isoformat_z(observed),
        "snapshot_id": _snapshot_id(items, observed),
        "summary": summary,
        "rankings": rankings,
        "safety": {
            "public_safe": True,
            "omits": [
                "authorization headers",
                "webhook URLs",
                "API tokens",
                "raw source payloads",
                "local file paths",
            ],
        },
    }
    return event


def public_node_id(node_id: str, mode: str = "hash", salt: str = "") -> str:
    if mode == "plain" and _plain_node_id_is_safe(node_id):
        return node_id
    digest = hashlib.sha256(f"{salt}:{node_id}".encode("utf-8")).hexdigest()[:12]
    return f"node_{digest}"


def _public_assessment(item: NodeAssessment, node_id_mode: str, salt: str) -> dict[str, Any]:
    offer = item.offer
    return {
        "rank": item.rank,
        "public_node_id": public_node_id(offer.stable_id(), node_id_mode, salt),
        "source": offer.source,
        "region": offer.region,
        "zone": offer.zone,
        "score": round(item.score, 2),
        "status": offer.status,
        "flags": item.flags(),
        "reasons": list(item.reasons),
        "capacity": {
            "cpu_available": round(offer.cpu_available, 4),
            "memory_available_gb": round(offer.memory_available_gb, 4),
            "gpu_available": round(offer.gpu_available, 4),
            "gpu_model": offer.gpu_model,
        },
        "price_hour_usd": offer.price_hour_usd,
        "updated_at": isoformat_z(offer.updated_at),
    }


def _summary(items: list[NodeAssessment]) -> dict[str, Any]:
    total = len(items)
    healthy = [item for item in items if not (item.stale or item.overloaded or item.unavailable)]
    stale_count = sum(1 for item in items if item.stale)
    overloaded_count = sum(1 for item in items if item.overloaded)
    unavailable_count = sum(1 for item in items if item.unavailable)
    regions = Counter(item.offer.region for item in items)
    available_ratio = (len(healthy) / total) if total else 0.0
    pressure = "normal"
    if total and available_ratio < 0.25:
        pressure = "critical"
    elif total and (available_ratio < 0.5 or stale_count or overloaded_count):
        pressure = "watch"
    return {
        "total_nodes": total,
        "healthy_nodes": len(healthy),
        "stale_nodes": stale_count,
        "overloaded_nodes": overloaded_count,
        "unavailable_nodes": unavailable_count,
        "total_cpu_available": round(sum(item.offer.cpu_available for item in items), 4),
        "total_memory_available_gb": round(sum(item.offer.memory_available_gb for item in items), 4),
        "total_gpu_available": round(sum(item.offer.gpu_available for item in items), 4),
        "regions": dict(sorted(regions.items())),
        "capacity_pressure": pressure,
    }


def _snapshot_id(items: list[NodeAssessment], observed: datetime) -> str:
    material = [isoformat_z(observed) or ""]
    for item in items:
        material.append(f"{item.rank}:{item.offer.source}:{item.offer.stable_id()}:{item.score:.4f}")
    digest = hashlib.sha256("|".join(material).encode("utf-8")).hexdigest()[:16]
    return f"cap_{digest}"


def _plain_node_id_is_safe(node_id: str) -> bool:
    if not node_id or "@" in node_id or "/" in node_id or "\\" in node_id:
        return False
    try:
        ipaddress.ip_address(node_id)
        return False
    except ValueError:
        return True
