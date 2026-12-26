from __future__ import annotations

import json

from market_data_chain import cli, runner
from market_data_chain.models import MarketRecord


def test_cli_once_and_export_use_temp_sqlite_without_network(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    db_path = tmp_path / "market.sqlite3"
    config_path.write_text(
        json.dumps(
            {
                "database": {"path": str(db_path)},
                "feeds": [
                    {
                        "name": "unit",
                        "type": "http_csv",
                        "url": "https://example.com/public/market-candles.csv",
                        "mapping": {
                            "symbol": "symbol",
                            "timestamp": "timestamp",
                            "close": "close",
                        },
                    }
                ],
                "outputs": [],
            }
        ),
        encoding="utf-8",
    )

    def fake_fetch_feed(feed):
        return [
            MarketRecord(
                source=feed["name"],
                symbol="DEMO",
                timestamp="2026-06-18T12:00:00Z",
                close=104.0,
                price=104.0,
            )
        ]

    monkeypatch.setattr(runner, "fetch_feed", fake_fetch_feed)

    assert cli.main(["--config", str(config_path), "once", "--no-publish"]) == 0
    once_output = capsys.readouterr().out
    assert "fetched=1" in once_output
    assert "stored=1" in once_output

    assert cli.main(["--config", str(config_path), "export", "--format", "json"]) == 0
    export_output = capsys.readouterr().out
    assert "DEMO" in export_output
    assert "104.0" in export_output
