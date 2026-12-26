from market_sentinel_bot.data import parse_csv, parse_json


def test_parse_csv_sorts_and_reads_volume():
    candles = parse_csv(
        """timestamp,open,high,low,close,volume
2026-06-18T13:01:00Z,10,12,9,11,200
2026-06-18T13:00:00Z,9,10,8,10,100
"""
    )

    assert [candle.close for candle in candles] == [10.0, 11.0]
    assert candles[-1].volume == 200.0


def test_parse_json_supports_wrapped_payload():
    candles = parse_json(
        """
        {
          "candles": [
            {"time": "2026-06-18T13:00:00Z", "open": 1, "high": 2, "low": 1, "close": 1.5}
          ]
        }
        """
    )

    assert len(candles) == 1
    assert candles[0].close == 1.5
