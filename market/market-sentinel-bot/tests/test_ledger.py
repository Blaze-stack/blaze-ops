from datetime import datetime, timezone

from market_sentinel_bot.ledger import PaperLedger
from market_sentinel_bot.models import Alert


def alert(action="buy"):
    return Alert(
        symbol="ABC",
        rule_type="percent_move",
        severity="warning",
        message="ABC moved",
        action=action,
        price=42.0,
        timestamp=datetime(2026, 6, 18, tzinfo=timezone.utc),
        details={},
    )


def test_paper_ledger_records_positions(tmp_path):
    ledger = PaperLedger(tmp_path / "ledger.sqlite")

    ledger.record_alert_action(alert("buy"), 2)
    ledger.record_alert_action(alert("sell"), 0.5)

    assert ledger.positions() == {"ABC": 1.5}
    assert len(ledger.trades()) == 2


def test_paper_ledger_ignores_alert_only_actions(tmp_path):
    ledger = PaperLedger(tmp_path / "ledger.sqlite")

    assert ledger.record_alert_action(alert(None), 1) is None
    assert ledger.positions() == {}
