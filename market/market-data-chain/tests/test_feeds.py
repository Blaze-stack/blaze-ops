from __future__ import annotations

from pathlib import Path

from market_data_chain import feeds


FIXTURES = Path(__file__).parent / "fixtures"


def test_http_csv_feed_parses_with_mapping(monkeypatch):
    payload = (FIXTURES / "sample.csv").read_bytes()

    def fake_fetch_url(url, headers=None, timeout=10):
        assert url == "https://example.com/public/market-candles.csv"
        assert headers == {}
        return payload

    monkeypatch.setattr(feeds, "fetch_url", fake_fetch_url)
    records = feeds.fetch_feed(
        {
            "name": "csv_test",
            "type": "http_csv",
            "url": "https://example.com/public/market-candles.csv",
            "interval": "1m",
            "mapping": {
                "symbol": "ticker",
                "timestamp": "time",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            },
        }
    )

    assert len(records) == 2
    assert records[0].symbol == "DEMO"
    assert records[0].close == 104.0
    assert records[1].volume == 14000.0


def test_http_json_feed_parses_nested_records(monkeypatch):
    payload = (FIXTURES / "sample.json").read_bytes()

    def fake_fetch_url(url, headers=None, timeout=10):
        return payload

    monkeypatch.setattr(feeds, "fetch_url", fake_fetch_url)
    records = feeds.fetch_feed(
        {
            "name": "json_test",
            "type": "http_json",
            "url": "https://example.com/public/market-snapshots.json",
            "records_path": "data.items",
            "mapping": {
                "symbol": "symbol",
                "timestamp": "observed_at",
                "price": "last",
                "volume": "volume",
            },
        }
    )

    assert len(records) == 1
    assert records[0].symbol == "DEMO"
    assert records[0].price == 104.25
    assert records[0].close == 104.25


def test_alpaca_bars_feed_uses_env_headers_without_live_network(monkeypatch):
    captured = {}
    monkeypatch.setenv("ALPACA_API_KEY_ID", "key-redacted")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "secret-redacted")

    def fake_fetch_url(url, headers=None, timeout=10):
        captured["url"] = url
        captured["headers"] = headers
        return b'{"bars":{"AAPL":[{"t":"2026-06-18T12:00:00Z","o":10,"h":12,"l":9,"c":11,"v":1000}]}}'

    monkeypatch.setattr(feeds, "fetch_url", fake_fetch_url)
    records = feeds.fetch_feed(
        {
            "name": "alpaca_test",
            "type": "alpaca_bars",
            "base_url": "https://data.alpaca.markets",
            "endpoint": "/v2/stocks/bars",
            "symbols": ["aapl"],
            "timeframe": "1Min",
            "limit": 1,
            "api_key_env": "ALPACA_API_KEY_ID",
            "secret_key_env": "ALPACA_API_SECRET_KEY",
        }
    )

    assert "symbols=AAPL" in captured["url"]
    assert captured["headers"]["APCA-API-KEY-ID"] == "key-redacted"
    assert captured["headers"]["APCA-API-SECRET-KEY"] == "secret-redacted"
    assert records[0].symbol == "AAPL"
    assert records[0].close == 11.0
