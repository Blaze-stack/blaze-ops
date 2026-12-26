from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

from .config import BotConfig
from .data import load_candles
from .indicators import evaluate_rules
from .ledger import PaperLedger
from .models import Alert, DISCLAIMER
from .outputs import emit_chainlog, emit_console, emit_discord


def run_once(
    config: BotConfig,
    *,
    emitters: tuple[str, ...] = ("console",),
    ledger: PaperLedger | None = None,
) -> dict[str, object]:
    active_ledger = ledger or PaperLedger(config.ledger_path)
    all_alerts: list[Alert] = []
    paper_trades: list[dict[str, object]] = []

    for item in config.watchlist:
        candles = load_candles(item.source, item.source_type)
        alerts = evaluate_rules(item.symbol, candles, item.rules)
        all_alerts.extend(alerts)
        for alert in alerts:
            paper_trade = active_ledger.record_alert_action(alert, config.position_size)
            if paper_trade:
                paper_trades.append(paper_trade)

    if "console" in emitters:
        emit_console(all_alerts)
    if "discord" in emitters:
        emit_discord(all_alerts)
    if "chainlog" in emitters:
        emit_chainlog(all_alerts)

    return {
        "alerts": [alert.to_dict() for alert in all_alerts],
        "paper_trades": paper_trades,
        "positions": active_ledger.positions(),
        "disclaimer": DISCLAIMER,
    }


def run_loop(
    config_loader: Callable[[], BotConfig],
    *,
    emitters: tuple[str, ...],
    stop_after: int | None = None,
) -> None:
    iterations = 0
    while True:
        config = config_loader()
        result = run_once(config, emitters=emitters)
        print(json.dumps({"status": "cycle_complete", "alerts": len(result["alerts"])}, sort_keys=True), flush=True)
        iterations += 1
        if stop_after is not None and iterations >= stop_after:
            return
        time.sleep(max(config.interval_seconds, 1))


def resolve_path(path: str) -> str:
    return str(Path(path).expanduser().resolve())
