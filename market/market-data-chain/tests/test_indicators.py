from __future__ import annotations

import pytest

from market_data_chain.indicators import calculate_indicators
from market_data_chain.models import MarketRecord


def test_calculate_indicators_sma_ema_and_rsi():
    records = [
        MarketRecord(source="unit", symbol="DEMO", timestamp=f"2026-06-18T12:0{index}:00Z", close=float(index), price=float(index))
        for index in range(1, 6)
    ]

    indicators = calculate_indicators(records, {"sma_windows": [3], "ema_windows": [3], "rsi_windows": [3]})

    assert indicators["sma_3"] == 4.0
    assert indicators["ema_3"] == pytest.approx(4.0625)
    assert indicators["rsi_3"] == 100.0
