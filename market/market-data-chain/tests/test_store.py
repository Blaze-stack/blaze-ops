from __future__ import annotations

from market_data_chain.models import MarketRecord
from market_data_chain.store import MarketStore


def test_sqlite_store_persists_history_and_ignores_duplicates(tmp_path):
    db_path = tmp_path / "market.sqlite3"
    record = MarketRecord(
        source="unit",
        symbol="DEMO",
        timestamp="2026-06-18T12:00:00Z",
        interval="1m",
        close=104.0,
        price=104.0,
        volume=123.0,
        raw={"symbol": "DEMO"},
    )

    with MarketStore(db_path) as store:
        assert store.upsert_record(record) is True
        assert store.upsert_record(record) is False
        history = store.get_history("demo", source="unit", interval="1m")
        exported = store.export_records(symbol="DEMO")

    assert len(history) == 1
    assert history[0].close == 104.0
    assert len(exported) == 1
    assert exported[0]["symbol"] == "DEMO"
