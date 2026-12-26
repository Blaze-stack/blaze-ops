from datetime import datetime, timedelta, timezone

from market_sentinel_bot.config import WatchRule
from market_sentinel_bot.indicators import evaluate_rules
from market_sentinel_bot.models import Candle


def make_candles(closes, volumes=None):
    start = datetime(2026, 6, 18, tzinfo=timezone.utc)
    volumes = volumes or [None] * len(closes)
    return [
        Candle(
            timestamp=start + timedelta(minutes=index),
            open=close,
            high=close,
            low=close,
            close=close,
            volume=volumes[index],
        )
        for index, close in enumerate(closes)
    ]


def test_percent_move_generates_alert_and_default_action():
    alerts = evaluate_rules(
        "ABC",
        make_candles([100, 101, 106]),
        [WatchRule("percent_move", {"window": 2, "threshold_percent": 4})],
    )

    assert len(alerts) == 1
    assert alerts[0].action == "buy"
    assert alerts[0].details["actual_percent"] > 4


def test_volume_spike_uses_average_when_volume_exists():
    alerts = evaluate_rules(
        "ABC",
        make_candles([10, 10, 10, 10, 10], [100, 100, 100, 100, 350]),
        [WatchRule("volume_spike", {"window": 4, "multiplier": 3})],
    )

    assert len(alerts) == 1
    assert alerts[0].rule_type == "volume_spike"


def test_sma_crossover_generates_bullish_alert():
    alerts = evaluate_rules(
        "ABC",
        make_candles([10, 10, 10, 10, 10, 10, 20]),
        [WatchRule("sma_crossover", {"short_window": 2, "long_window": 5})],
    )

    assert len(alerts) == 1
    assert alerts[0].action == "buy"
    assert "bullish" in alerts[0].message
