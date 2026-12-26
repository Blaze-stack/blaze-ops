# market-data-chain

`market-data-chain` is a deployable Python 3.9+ CLI/service for recording public-safe market snapshots and candles from configurable HTTP JSON/CSV feeds. When Alpaca-compatible market-data API keys are supplied, it can read market-data bar endpoints, normalize records, store SQLite history, calculate simple indicators, and publish `market.snapshot` / `market.alert` events to Chainlog or Discord.

This project is for data logging and alerting only. It does not place trades, submit orders, move money, manage positions, or call brokerage order endpoints.

## Features

- Configurable no-auth HTTP JSON and CSV feed adapters
- Alpaca-compatible market-data bar adapter using environment variables for keys
- Normalized snapshot/candle records with symbol, timestamp, OHLC, price, and volume
- SQLite history with duplicate-safe inserts
- Simple indicators: SMA, EMA, RSI
- Alert rules for threshold and crossing conditions
- Public-safe event payloads for `market.snapshot` and `market.alert`
- Chainlog HTTP JSON publishing and Discord webhook publishing
- CLI modes for one-shot collection, service loop collection, and SQLite export

## Install

```powershell
cd "C:\Users\Bigbo\OneDrive\Documents\github revamp\market-data-chain"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

Check the CLI:

```powershell
market-data-chain --help
```

## Quick Start

Create a config from the example:

```powershell
Copy-Item .\config.example.json .\config.json
```

Edit `config.json`, then run one collection pass:

```powershell
market-data-chain --config .\config.json once
```

Run continuously:

```powershell
market-data-chain --config .\config.json loop --interval 60
```

Export stored records:

```powershell
market-data-chain --config .\config.json export --format csv --output .\market-history.csv
market-data-chain --config .\config.json export --format json
```

## Feed Configuration

### No-auth CSV feed

Use `type: "http_csv"` for CSV feeds. The `mapping` values are CSV column names.

```json
{
  "name": "sample_csv",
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
    "volume": "volume"
  }
}
```

### No-auth JSON feed

Use `type: "http_json"` for JSON feeds. `records_path` is an optional dot path to the list of rows.

```json
{
  "name": "sample_json",
  "type": "http_json",
  "url": "https://example.com/public/market-snapshots.json",
  "records_path": "data.items",
  "interval": "snapshot",
  "mapping": {
    "symbol": "symbol",
    "timestamp": "observed_at",
    "price": "last",
    "volume": "volume"
  }
}
```

### Alpaca-compatible market data

Use `type: "alpaca_bars"` for Alpaca-style bar responses. Keys are read from environment variables and are never printed by the CLI.

```json
{
  "name": "alpaca_demo",
  "type": "alpaca_bars",
  "base_url": "https://data.alpaca.markets",
  "endpoint": "/v2/stocks/bars",
  "symbols": ["AAPL", "MSFT"],
  "timeframe": "1Min",
  "limit": 1,
  "api_key_env": "ALPACA_API_KEY_ID",
  "secret_key_env": "ALPACA_API_SECRET_KEY",
  "interval": "1m"
}
```

Set the keys only in your shell or secret manager:

```powershell
$env:ALPACA_API_KEY_ID = "redacted"
$env:ALPACA_API_SECRET_KEY = "redacted"
```

The adapter is intentionally limited to market-data bars. Do not configure trading, order, transfer, account, or position endpoints; the loader rejects known brokerage-action paths.

## Indicators

Configure indicator windows globally:

```json
{
  "indicators": {
    "sma_windows": [3, 5, 20],
    "ema_windows": [5, 20],
    "rsi_windows": [14]
  }
}
```

Indicators are calculated from stored history for the same symbol, source, and interval. Event keys are named like `sma_5`, `ema_20`, and `rsi_14`.

## Alert Rules

Rules can compare record fields or indicator fields.

```json
{
  "name": "demo_close_above_105",
  "symbol": "DEMO",
  "field": "close",
  "operator": ">=",
  "threshold": 105,
  "severity": "info",
  "message": "{symbol} close is {value} which met {operator} {threshold}"
}
```

Supported operators:

- `>`, `>=`, `<`, `<=`, `==`, `!=`
- `crosses_above`, `crosses_below`

Indicator fields use `indicator.<name>`, for example `indicator.sma_5`.

## Outputs

### Chainlog

Chainlog output posts the event JSON directly to the configured endpoint:

```json
{
  "type": "chainlog",
  "enabled": true,
  "url": "http://localhost:8080/events",
  "timeout_seconds": 5
}
```

### Discord

Discord output reads the webhook URL from an environment variable:

```json
{
  "type": "discord",
  "enabled": true,
  "webhook_url_env": "DISCORD_WEBHOOK_URL",
  "timeout_seconds": 5
}
```

### Stdout

For local inspection, enable stdout output:

```json
{
  "type": "stdout",
  "enabled": true
}
```

The event payloads contain normalized market data, indicator values, alert metadata, and a safety disclaimer. They do not include feed headers, API keys, webhook URLs, or raw credentials.

## CLI Reference

```powershell
market-data-chain --config .\config.json once [--no-publish]
market-data-chain --config .\config.json loop [--interval 60] [--iterations 10] [--no-publish]
market-data-chain --config .\config.json export [--format json|csv] [--symbol AAPL] [--limit 100] [--output path]
```

## Development

Run tests:

```powershell
python -m pytest
```

Build a wheel/sdist if desired:

```powershell
python -m pip install build
python -m build
```

## Safety Boundaries

- No broker order endpoints
- No live brokerage order execution
- No money movement
- No credential printing
- No account, transfer, position, or trading endpoint clients

This tool is suitable for market-data collection, local research logs, and public-safe alert fanout. It is not a trading bot.
