from __future__ import annotations

from datetime import datetime
from typing import Iterable

from .config import ScoringConfig
from .models import CapacityOffer, NodeAssessment, utc_now


def assess_offers(
    offers: Iterable[CapacityOffer],
    config: ScoringConfig,
    observed_at: datetime | None = None,
) -> list[NodeAssessment]:
    offer_list = list(offers)
    observed = observed_at or utc_now()
    max_cpu = max((offer.cpu_available for offer in offer_list), default=0.0)
    max_memory = max((offer.memory_available_gb for offer in offer_list), default=0.0)
    max_gpu = max((offer.gpu_available for offer in offer_list), default=0.0)
    max_network = max((offer.network_mbps or 0.0 for offer in offer_list), default=0.0)
    prices = [offer.price_hour_usd for offer in offer_list if offer.price_hour_usd is not None and offer.price_hour_usd >= 0]
    min_price = min(prices) if prices else None
    max_price = max(prices) if prices else None

    assessments = [
        _assess_one(offer, config, observed, max_cpu, max_memory, max_gpu, max_network, min_price, max_price)
        for offer in offer_list
    ]
    assessments.sort(key=lambda item: item.score, reverse=True)
    for index, assessment in enumerate(assessments, start=1):
        assessment.rank = index
    return assessments


def availability_ratio(offer: CapacityOffer) -> float:
    ratios: list[float] = []
    if offer.cpu_total > 0:
        ratios.append(_safe_ratio(offer.cpu_available, offer.cpu_total))
    if offer.memory_total_gb > 0:
        ratios.append(_safe_ratio(offer.memory_available_gb, offer.memory_total_gb))
    if offer.gpu_total > 0:
        ratios.append(_safe_ratio(offer.gpu_available, offer.gpu_total))
    if not ratios:
        return 0.0
    return max(0.0, min(sum(ratios) / len(ratios), 1.0))


def detect_stale(offer: CapacityOffer, config: ScoringConfig, observed_at: datetime | None = None) -> bool:
    observed = observed_at or utc_now()
    if offer.updated_at is None:
        return True
    age = (observed - offer.updated_at).total_seconds()
    return age > config.stale_after_seconds


def detect_overloaded(offer: CapacityOffer, config: ScoringConfig) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if offer.cpu_load is not None and offer.cpu_load >= config.overload_load_threshold:
        reasons.append("high_cpu_load")
    if offer.memory_load is not None and offer.memory_load >= config.overload_load_threshold:
        reasons.append("high_memory_load")
    if offer.running_jobs is not None and offer.max_jobs:
        if _safe_ratio(offer.running_jobs, offer.max_jobs) >= config.overload_load_threshold:
            reasons.append("job_slots_saturated")
    if availability_ratio(offer) < config.min_available_ratio:
        reasons.append("low_available_capacity")
    return bool(reasons), reasons


def _assess_one(
    offer: CapacityOffer,
    config: ScoringConfig,
    observed: datetime,
    max_cpu: float,
    max_memory: float,
    max_gpu: float,
    max_network: float,
    min_price: float | None,
    max_price: float | None,
) -> NodeAssessment:
    reasons: list[str] = []
    stale = detect_stale(offer, config, observed)
    if stale:
        reasons.append("stale_heartbeat" if offer.updated_at else "missing_heartbeat")
    overloaded, overload_reasons = detect_overloaded(offer, config)
    reasons.extend(overload_reasons)
    unavailable = offer.status in {"unavailable", "offline", "disabled", "draining", "error", "failed"}
    if unavailable:
        reasons.append("unavailable_status")

    availability = availability_ratio(offer)
    freshness = _freshness_score(offer, config, observed)
    price = _price_score(offer, min_price, max_price)
    factors = {
        "availability": availability,
        "cpu": _safe_ratio(offer.cpu_available, max_cpu) if max_cpu > 0 else 0.0,
        "memory": _safe_ratio(offer.memory_available_gb, max_memory) if max_memory > 0 else 0.0,
        "gpu": _safe_ratio(offer.gpu_available, max_gpu) if max_gpu > 0 else 1.0,
        "price": price,
        "reliability": offer.reliability if offer.reliability is not None else 0.6,
        "freshness": freshness,
        "network": _safe_ratio(offer.network_mbps or 0.0, max_network) if max_network > 0 else 0.5,
    }
    total_weight = sum(config.weights.values()) or 1.0
    raw_score = sum(config.weights.get(name, 0.0) * factors.get(name, 0.0) for name in config.weights) / total_weight
    score = raw_score * 100
    if stale:
        score *= 0.25
    if overloaded:
        score *= 0.55
    if unavailable:
        score = 0.0

    return NodeAssessment(
        offer=offer,
        score=round(score, 4),
        stale=stale,
        overloaded=overloaded,
        unavailable=unavailable,
        availability_ratio=availability,
        freshness_score=freshness,
        price_score=price,
        reasons=_dedupe(reasons),
    )


def _freshness_score(offer: CapacityOffer, config: ScoringConfig, observed: datetime) -> float:
    if offer.updated_at is None:
        return 0.0
    age = max((observed - offer.updated_at).total_seconds(), 0.0)
    return max(0.0, min(1 - (age / config.stale_after_seconds), 1.0))


def _price_score(offer: CapacityOffer, min_price: float | None, max_price: float | None) -> float:
    if offer.price_hour_usd is None or offer.price_hour_usd < 0:
        return 0.55
    if min_price is None or max_price is None or min_price == max_price:
        return 1.0
    return max(0.0, min((max_price - offer.price_hour_usd) / (max_price - min_price), 1.0))


def _safe_ratio(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return max(0.0, min(float(numerator) / float(denominator), 1.0))


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            output.append(item)
    return output
