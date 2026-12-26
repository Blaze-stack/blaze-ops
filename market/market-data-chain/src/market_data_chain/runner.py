from __future__ import annotations

from dataclasses import dataclass, field

from .alerts import evaluate_alerts
from .config import AppConfig
from .feeds import fetch_feed
from .indicators import calculate_indicators
from .models import OutputResult
from .outputs import build_alert_event, build_snapshot_event, publish_event
from .store import MarketStore


@dataclass
class RunSummary:
    fetched: int = 0
    stored: int = 0
    snapshots: int = 0
    alerts: int = 0
    output_results: list[OutputResult] = field(default_factory=list)

    def output_status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for result in self.output_results:
            key = f"{result.output_type}:{result.status}"
            counts[key] = counts.get(key, 0) + 1
        return counts


def run_once(config: AppConfig, publish: bool = True) -> RunSummary:
    summary = RunSummary()
    history_limit = _history_limit(config)
    with MarketStore(config.database_path) as store:
        for feed in config.feeds:
            records = fetch_feed(feed)
            summary.fetched += len(records)
            for record in records:
                inserted = store.upsert_record(record)
                if not inserted:
                    continue
                summary.stored += 1
                history = store.get_history(
                    record.symbol,
                    limit=history_limit,
                    source=record.source,
                    interval=record.interval,
                )
                previous_record = history[-2] if len(history) >= 2 else None
                indicators = calculate_indicators(history, config.indicators)
                previous_indicators = calculate_indicators(history[:-1], config.indicators) if previous_record else {}

                snapshot_event = build_snapshot_event(record, indicators)
                summary.snapshots += 1
                if publish:
                    summary.output_results.extend(publish_event(config.outputs, snapshot_event))

                alert_payloads = evaluate_alerts(
                    record,
                    previous_record=previous_record,
                    indicators=indicators,
                    rules=config.alerts,
                    previous_indicators=previous_indicators,
                )
                for alert_payload in alert_payloads:
                    alert_event = build_alert_event(record, alert_payload, indicators)
                    summary.alerts += 1
                    if publish:
                        summary.output_results.extend(publish_event(config.outputs, alert_event))
    return summary


def _history_limit(config: AppConfig) -> int:
    windows: list[int] = []
    for key in ("sma_windows", "ema_windows", "rsi_windows"):
        windows.extend(int(value) for value in config.indicators.get(key, []))
    return max(windows + [20]) + 2
