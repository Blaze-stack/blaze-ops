# Market Sentinel Bot

Market Sentinel Bot is a deployable Python CLI/service loop for market alerts and paper-trading simulation. It reads candles from local CSV/JSON files or HTTP endpoints, evaluates simple rules, emits JSON alerts, optionally sends notifications to Discord and Chainlog, and records simulated paper trades in SQLite.

This project does **not** place live trades, does **not** connect to broker APIs, and is **not financial advice**.

## Features

- Once mode for scheduled jobs and loop mode for long-running service use.
- YAML or JSON watchlist config.
- Candle sources from `http://`, `https://`, local `.csv`, or local `.json`.
- Indicators: SMA crossover, percent move, and volume spike when volume exists.
- Outputs: console JSON, optional Discord webhook, optional Chainlog Server.
- SQLite paper ledger for simulated buy/sell actions.
- No credential printing. Webhook URLs are read from environment variables and are never included in alert payloads.

## Install

```powershell
cd "C:\Users\Bigbo\OneDrive\Documents\github revamp\market-sentinel-bot"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Configure

Start with `examples/watchlist.yaml`:

```yaml
interval_seconds: 60
ledger_path: ./market_sentinel.sqlite
position_size: 1
watchlist:
  - symbol: EXAMPLE
    source: ./examples/sample-candles.csv
    source_type: csv
    rules:
      - type: percent_move
        window: 2
        threshold_percent: 3
        action: buy
      - type: volume_spike
        window: 4
        multiplier: 2
```

Supported rule types:

- `percent_move`: `window`, `threshold_percent`, optional `action`.
- `sma_crossover`: `short_window`, `long_window`, optional `action`.
- `volume_spike`: `window`, `multiplier`, optional `action`.

An `action` of `buy` or `sell` creates a simulated paper ledger trade. Missing or unsupported actions emit alerts only.

## Run

Run once and print alerts to stdout:

```powershell
market-sentinel --config examples/watchlist.yaml --mode once --emit console --print-summary
```

Run as a service loop:

```powershell
market-sentinel --config examples/watchlist.yaml --mode loop --emit console
```

Enable Discord:

```powershell
$env:DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/..."
market-sentinel --config examples/watchlist.yaml --mode once --emit console --emit discord
```

Enable Chainlog:

```powershell
$env:CHAINLOG_URL = "https://chainlog.example/events"
market-sentinel --config examples/watchlist.yaml --mode once --emit chainlog
```

## Deploy

For a simple server or VM deployment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
market-sentinel --config C:\path\to\watchlist.yaml --mode loop --emit console --emit discord
```

For Docker or process managers, run the same command as the container/process entrypoint. Persist the configured `ledger_path` on a durable volume if you want paper history to survive redeploys.

## Test

```powershell
python -m pytest
```

## Candle Formats

CSV files need these headers:

```csv
timestamp,open,high,low,close,volume
2026-06-18T13:00:00Z,100,101,99,100,1000
```

JSON can be a list or an object containing `candles`, `data`, or `results`:

```json
{
  "candles": [
    {"timestamp": "2026-06-18T13:00:00Z", "open": 100, "high": 101, "low": 99, "close": 100, "volume": 1000}
  ]
}
```

## Safety Boundaries

- Paper trading only.
- No broker integration.
- No live orders.
- No secrets in config examples or logs.
- Alerts include the disclaimer: Market Sentinel Bot is for alerts and paper trading only. It does not place live trades and is not financial advice.
