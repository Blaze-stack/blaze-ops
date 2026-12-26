from market_sentinel_bot.bot import run_once
from market_sentinel_bot.config import BotConfig, WatchItem, WatchRule
from market_sentinel_bot.ledger import PaperLedger


def test_run_once_generates_alert_and_paper_trade(tmp_path):
    csv_path = tmp_path / "candles.csv"
    ledger = PaperLedger(tmp_path / "ledger.sqlite")
    csv_path.write_text(
        """timestamp,open,high,low,close,volume
2026-06-18T13:00:00Z,100,100,100,100,100
2026-06-18T13:01:00Z,100,106,100,106,100
""",
        encoding="utf-8",
    )
    config = BotConfig(
        ledger_path=str(tmp_path / "ledger.sqlite"),
        position_size=3,
        watchlist=[
            WatchItem(
                symbol="ABC",
                source=str(csv_path),
                source_type="csv",
                rules=[WatchRule("percent_move", {"window": 2, "threshold_percent": 5, "action": "buy"})],
            )
        ],
    )

    result = run_once(config, emitters=(), ledger=ledger)

    assert len(result["alerts"]) == 1
    assert result["positions"] == {"ABC": 3.0}
