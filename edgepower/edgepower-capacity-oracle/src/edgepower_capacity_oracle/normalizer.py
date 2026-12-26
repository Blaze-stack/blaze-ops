from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Iterable

from .models import CapacityOffer, utc_now
from .sources import SourceResult

_NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")


def normalize_results(results: Iterable[SourceResult], observed_at: datetime | None = None) -> list[CapacityOffer]:
    observed = observed_at or utc_now()
    offers: list[CapacityOffer] = []
    for result in results:
        offers.extend(normalize_payload(result.source, result.payload, observed_at=observed))
    return offers


def normalize_payload(source: str, payload: Any, observed_at: datetime | None = None) -> list[CapacityOffer]:
    observed = observed_at or utc_now()
    records = list(iter_capacity_records(payload))
    return [normalize_record(source, record, observed) for record in records]


def iter_capacity_records(payload: Any) -> Iterable[dict[str, Any]]:
    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict):
                yield item
        return

    if not isinstance(payload, dict):
        return

    for key in ("offers", "nodes", "capacity", "capacity_offers", "machines", "workers", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    yield item
            return
        if isinstance(value, dict):
            nested = list(iter_capacity_records(value))
            if nested:
                yield from nested
                return

    data = payload.get("data")
    if isinstance(data, (dict, list)):
        nested = list(iter_capacity_records(data))
        if nested:
            yield from nested
            return

    if _looks_like_capacity_record(payload):
        yield payload


def normalize_record(source: str, record: dict[str, Any], observed_at: datetime | None = None) -> CapacityOffer:
    observed = observed_at or utc_now()
    node_id = _first_text(
        record,
        "node_id",
        "nodeId",
        "node.id",
        "machine_id",
        "worker_id",
        "host_id",
        "id",
        "name",
    )
    offer_id = _first_text(record, "offer_id", "offerId", "id")
    provider_id = _first_text(record, "provider_id", "providerId", "provider", "owner_id", "account")
    status = _canonical_status(_first_text(record, "status", "state", "availability", default="unknown"))

    cpu_total = _first_number(
        record,
        "cpu_total",
        "cpu_cores",
        "cpu.total",
        "cpu.cores",
        "capacity.cpu_cores",
        "capacity.cpu.total",
        "resources.cpu_cores",
        "resources.cpu",
    )
    cpu_load = _first_ratio(record, "cpu_load", "load.cpu", "utilization.cpu", "metrics.cpu_load", "capacity.load.cpu")
    cpu_available = _first_number(
        record,
        "cpu_available",
        "free_cpu_cores",
        "cpu.available",
        "cpu.free",
        "capacity.free_cpu_cores",
        "capacity.cpu.available",
        "resources.cpu_available",
    )
    if cpu_available is None and cpu_total is not None and cpu_load is not None:
        cpu_available = max(cpu_total * (1 - cpu_load), 0.0)

    memory_total_gb = _first_memory_gb(
        record,
        "memory_total_gb",
        "memory_gb",
        "ram_gb",
        "memory.gb",
        "memory.total_gb",
        "memory.totalGb",
        "capacity.memory_gb",
        "capacity.memory_mb",
        "resources.memory_gb",
    )
    memory_load = _first_ratio(record, "memory_load", "load.memory", "utilization.memory", "metrics.memory_load")
    memory_available_gb = _first_memory_gb(
        record,
        "memory_available_gb",
        "free_memory_gb",
        "memory.available_gb",
        "memory.availableGb",
        "memory.free_gb",
        "capacity.free_memory_gb",
        "capacity.free_memory_mb",
        "resources.memory_available_gb",
    )
    if memory_available_gb is None and memory_total_gb is not None and memory_load is not None:
        memory_available_gb = max(memory_total_gb * (1 - memory_load), 0.0)

    gpu_total = _first_number(
        record,
        "gpu_total",
        "gpu_count",
        "gpus",
        "gpu.count",
        "capacity.gpu_count",
        "resources.gpu_count",
        "resources.gpu.count",
    )
    if gpu_total is None:
        gpu_total = _gpu_list_count(record, "gpu", "gpus", "resources.gpus")
    gpu_available = _first_number(
        record,
        "gpu_available",
        "free_gpu_count",
        "gpu.available",
        "gpu.free",
        "capacity.free_gpu_count",
        "resources.gpu_available",
    )
    if gpu_available is None and gpu_total is not None:
        gpu_available = gpu_total if status in {"available", "online", "ready", "healthy", "idle"} else 0.0

    return CapacityOffer(
        source=source,
        node_id=node_id or offer_id or f"{source}:unknown",
        offer_id=offer_id,
        provider_id=provider_id,
        region=_first_text(record, "region", "location.region", "geo.region", default="unknown") or "unknown",
        zone=_first_text(record, "zone", "availability_zone", "location.zone", default=""),
        status=status,
        cpu_total=_nonnegative(cpu_total),
        cpu_available=_clamp_available(cpu_available, cpu_total),
        memory_total_gb=_nonnegative(memory_total_gb),
        memory_available_gb=_clamp_available(memory_available_gb, memory_total_gb),
        gpu_total=_nonnegative(gpu_total),
        gpu_available=_clamp_available(gpu_available, gpu_total),
        gpu_model=_first_text(record, "gpu_model", "gpu.model", "resources.gpu.model", default=""),
        price_hour_usd=_first_number(
            record,
            "price_hour_usd",
            "price_usd_per_hour",
            "hourly_usd",
            "price.hourlyUsd",
            "price.usd_per_hour",
            "pricing.usd_per_hour",
            "pricing.hourly_usd",
            "ask.usd_per_hour",
        ),
        reliability=_normalize_reliability(_first_number(record, "reliability", "health_score", "reputation", "provider.reliability")),
        network_mbps=_first_number(record, "network_mbps", "bandwidth_mbps", "network.mbps", "network.bandwidth_mbps"),
        cpu_load=cpu_load,
        memory_load=memory_load,
        running_jobs=_first_int(record, "running_jobs", "jobs.running", "workload.running"),
        max_jobs=_first_int(record, "max_jobs", "jobs.max", "workload.max"),
        updated_at=_first_datetime(record, "updated_at", "last_seen", "lastSeen", "heartbeat_at", "seenAt", "timestamp"),
        observed_at=observed,
        labels=_labels(record),
    )


def _looks_like_capacity_record(record: dict[str, Any]) -> bool:
    keys = {key.lower() for key in record.keys()}
    return bool(keys & {"node_id", "nodeid", "cpu_cores", "capacity", "resources", "lastseen", "heartbeat_at"})


def _get_path(record: dict[str, Any], path: str) -> Any:
    current: Any = record
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        if part in current:
            current = current[part]
            continue
        lower_match = next((key for key in current if key.lower() == part.lower()), None)
        if lower_match is None:
            return None
        current = current[lower_match]
    return current


def _first_text(record: dict[str, Any], *paths: str, default: str = "") -> str:
    for path in paths:
        value = _get_path(record, path)
        if value is None or isinstance(value, (dict, list)):
            continue
        text = str(value).strip()
        if text:
            return text
    return default


def _first_number(record: dict[str, Any], *paths: str) -> float | None:
    for path in paths:
        value = _get_path(record, path)
        parsed = _to_number(value)
        if parsed is not None:
            return parsed
    return None


def _first_memory_gb(record: dict[str, Any], *paths: str) -> float | None:
    for path in paths:
        value = _get_path(record, path)
        parsed = _to_number(value)
        if parsed is None:
            continue
        lower = path.lower()
        text = str(value).lower()
        if lower.endswith("_mb") or lower.endswith(".mb") or "memory_mb" in lower or " mb" in text or text.endswith("mb"):
            return parsed / 1024
        return parsed
    return None


def _first_int(record: dict[str, Any], *paths: str) -> int | None:
    value = _first_number(record, *paths)
    if value is None:
        return None
    return int(value)


def _first_ratio(record: dict[str, Any], *paths: str) -> float | None:
    for path in paths:
        value = _get_path(record, path)
        parsed = _to_number(value)
        if parsed is None:
            continue
        if isinstance(value, str) and "%" in value:
            parsed = parsed / 100
        elif parsed > 1:
            parsed = parsed / 100
        return max(0.0, min(parsed, 1.0))
    return None


def _first_datetime(record: dict[str, Any], *paths: str) -> datetime | None:
    for path in paths:
        value = _get_path(record, path)
        parsed = _to_datetime(value)
        if parsed is not None:
            return parsed
    return None


def _to_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        match = _NUMBER_RE.search(value.replace(",", ""))
        if match:
            return float(match.group(0))
    return None


def _to_datetime(value: Any) -> datetime | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.isdigit():
            return datetime.fromtimestamp(float(text), tz=timezone.utc)
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    return None


def _canonical_status(value: str) -> str:
    status = value.strip().lower() if value else "unknown"
    if status in {"available", "online", "ready", "healthy", "idle", "offered"}:
        return "available"
    if status in {"unavailable", "offline", "draining", "disabled", "error", "failed"}:
        return "unavailable"
    return status or "unknown"


def _normalize_reliability(value: float | None) -> float | None:
    if value is None:
        return None
    if value > 1:
        value = value / 100
    return max(0.0, min(value, 1.0))


def _nonnegative(value: float | None) -> float:
    if value is None:
        return 0.0
    return max(0.0, float(value))


def _clamp_available(value: float | None, total: float | None) -> float:
    available = _nonnegative(value)
    if total is None:
        return available
    return max(0.0, min(available, _nonnegative(total)))


def _gpu_list_count(record: dict[str, Any], *paths: str) -> float | None:
    for path in paths:
        value = _get_path(record, path)
        if isinstance(value, list):
            return float(len(value))
    return None


def _labels(record: dict[str, Any]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for key in ("labels", "tags"):
        value = record.get(key)
        if isinstance(value, dict):
            for label_key, label_value in value.items():
                if isinstance(label_value, (str, int, float, bool)):
                    labels[str(label_key)] = str(label_value)
    return labels
