from __future__ import annotations

import json

import pytest

from market_data_chain.config import ConfigError, load_config


def test_config_rejects_known_brokerage_action_endpoint(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "database": {"path": "market.sqlite3"},
                "feeds": [
                    {
                        "name": "bad",
                        "type": "alpaca_bars",
                        "base_url": "https://paper-api.alpaca.markets",
                        "endpoint": "/v2/orders",
                        "symbols": ["AAPL"],
                        "api_key_env": "KEY",
                        "secret_key_env": "SECRET",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ConfigError):
        load_config(config_path)
