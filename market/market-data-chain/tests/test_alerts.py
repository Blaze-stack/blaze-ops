from __future__ import annotations

from market_data_chain.alerts import evaluate_alerts
from market_data_chain.models import MarketRecord


def test_alert_rule_threshold_fires_for_matching_symbol():
    record = MarketRecord(source="unit", symbol="DEMO", timestamp="2026-06-18T12:01:00Z", close=107.0, price=107.0)
    alerts = evaluate_alerts(
        record,
        previous_record=None,
        indicators={},
        rules=[
            {
                "name": "close_above",
                "symbol": "DEMO",
                "field": "close",
                "operator": ">=",
                "threshold": 105,
                "message": "{symbol} close {value}",
            }
        ],
    )

    assert len(alerts) == 1
    assert alerts[0]["name"] == "close_above"
    assert alerts[0]["message"] == "DEMO close 107.0"


def test_alert_rule_crosses_above_uses_previous_record():
    previous = MarketRecord(source="unit", symbol="DEMO", timestamp="2026-06-18T12:00:00Z", close=104.0, price=104.0)
    current = MarketRecord(source="unit", symbol="DEMO", timestamp="2026-06-18T12:01:00Z", close=107.0, price=107.0)

    alerts = evaluate_alerts(
        current,
        previous_record=previous,
        indicators={},
        rules=[{"name": "cross", "field": "close", "operator": "crosses_above", "threshold": 105}],
    )

    assert len(alerts) == 1
    assert alerts[0]["value"] == 107.0


def test_alert_rule_can_use_indicator_field():
    record = MarketRecord(source="unit", symbol="DEMO", timestamp="2026-06-18T12:01:00Z", close=107.0, price=107.0)

    alerts = evaluate_alerts(
        record,
        previous_record=None,
        indicators={"sma_3": 106.0},
        rules=[{"name": "sma", "field": "indicator.sma_3", "operator": ">", "threshold": 105}],
    )

    assert len(alerts) == 1
    assert alerts[0]["field"] == "indicator.sma_3"
