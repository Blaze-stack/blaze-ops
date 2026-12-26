from __future__ import annotations

import pytest

from market_data_chain.normalize import NormalizationError, normalize_record, parse_timestamp


def test_normalize_record_uppercases_symbol_and_falls_back_price_to_close():
    record = normalize_record(
        {
            "ticker": "demo",
            "time": "2026-06-18T07:00:00-05:00",
            "last": "1,234.50",
            "volume": "10",
        },
        mapping={"symbol": "ticker", "timestamp": "time", "price": "last", "volume": "volume"},
        source="unit",
        interval="snapshot",
    )

    assert record.symbol == "DEMO"
    assert record.timestamp == "2026-06-18T12:00:00Z"
    assert record.price == 1234.5
    assert record.close == 1234.5


def test_parse_timestamp_accepts_epoch_milliseconds():
    assert parse_timestamp(1_781_784_000_000) == "2026-06-18T12:00:00Z"


def test_normalize_record_requires_price_or_close():
    with pytest.raises(NormalizationError):
        normalize_record(
            {"symbol": "DEMO", "timestamp": "2026-06-18T12:00:00Z"},
            mapping=None,
            source="unit",
        )
