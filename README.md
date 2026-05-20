# ScalpSignal Pro

Real-time scalp trading signal engine for NSE instruments. Aggregates live tick data from the Zerodha Kite WebSocket (or a built-in simulator), detects candlestick patterns and technical indicators across multiple timeframes, and emits scored BUY / SELL signals through a web dashboard and REST API.

---

## Table of Contents

1. [Features](#features)
2. [Prerequisites](#prerequisites)
3. [Installation](#installation)
4. [Configuration](#configuration)
5. [Running the Application](#running-the-application)
6. [Validate the Setup](#validate-the-setup)
7. [Web Dashboard](#web-dashboard)
8. [REST API Reference](#rest-api-reference)
9. [Running Tests](#running-tests)
10. [Project Structure](#project-structure)
11. [Troubleshooting](#troubleshooting)

---

## Features

- **Dual-mode operation** — live Zerodha Kite WebSocket feed or built-in regime-based tick simulator; toggle between them at runtime from the UI
- **Multi-timeframe analysis** — 1-minute and 5-minute candles evaluated independently
- **Signal scoring** — 5 signal sources (candlestick patterns, EMA crossover, RSI, VWAP deviation, volume spike) combine into a single score; signals only emit when `|score| ≥ 4`
- **Web dashboard** — live-updating signal feed, price tickers, and session stats at `http://localhost:8000`
- **REST API** — JSON endpoints for signals, prices, stats, and mode control
- **Terminal dashboard** — Rich table in the console showing the last 30 signals

---

## Prerequisites

| Requirement | Version |
|-------------|---------|
| Python | 3.12+ |
| pip | any recent |
| Zerodha Kite account | only for live mode |

No database, no broker dependency for simulate mode.

---

## Installation

### 1. Clone or unzip the project

```bash
cd /path/to/scalp-trading
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Packages installed:

| Package | Version | Purpose |
|---------|---------|---------|
| `kiteconnect` | 5.0.1 | Zerodha WebSocket + REST client |
| `pandas` | 2.2.2 | Candle DataFrame operations |
| `numpy` | 1.26.4 | RSI / EMA calculations |
| `pandas-ta` | 0.3.14b | Technical analysis helpers |
| `fastapi` | 0.111.0 | REST API + dashboard server |
| `uvicorn` | 0.30.1 | ASGI server |
| `websockets` | 12.0 | WebSocket support |
| `python-dotenv` | 1.0.1 | `.env` file loading |
| `rich` | 13.7.1 | Terminal dashboard |
| `pydantic` | 2.7.1 | Settings validation |

---

## Configuration

### Environment variables

Copy the example file and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env`:

```env
KITE_API_KEY=your_api_key_here
KITE_API_SECRET=your_api_secret_here
KITE_ACCESS_TOKEN=your_access_token_here
```

> **Simulate mode does not require any credentials.** Leave the `.env` values blank or omit the file entirely if you only use `--simulate`.

### Kite access token

The access token expires daily. To generate one:

1. Log in to [kite.trade/connect/login](https://kite.trade/connect/login) with your API key
2. After authorisation, extract the `request_token` from the redirect URL
3. Exchange it for an access token:

```python
from kiteconnect import KiteConnect
kite = KiteConnect(api_key="YOUR_API_KEY")
data = kite.generate_session("REQUEST_TOKEN", api_secret="YOUR_API_SECRET")
print(data["access_token"])  # paste this into .env
```

### Signal and instrument settings

All tunable parameters live in `config/settings.py`. They can also be overridden via environment variables (Pydantic reads them automatically).

| Setting | Default | Description |
|---------|---------|-------------|
| `timeframes` | `[60, 300]` | Candle sizes in seconds (1m, 5m) |
| `watchlist` | `["NSE:NIFTY50", "NSE:BANKNIFTY"]` | Instruments to watch |
| `ema_fast` | `9` | Fast EMA period |
| `ema_slow` | `21` | Slow EMA period |
| `rsi_oversold` | `30.0` | RSI threshold for bullish signal |
| `rsi_overbought` | `70.0` | RSI threshold for bearish signal |
| `vwap_deviation_pct` | `0.5` | % from VWAP to trigger signal |
| `volume_spike_multiplier` | `2.0` | Volume ratio vs 20-candle average |

---

## Running the Application

### Simulate mode (no credentials needed)

```bash
python main.py
```

The simulator runs at **10× real time**. The first signals appear within ~2 minutes as the 22-candle warmup completes.

### Live mode (Kite credentials required)

```bash
python main.py --live
```

Connects to the Kite WebSocket, resolves instrument tokens for the watchlist, and subscribes to full-mode tick data.

### Custom port

```bash
python main.py --port 9000
```

### Stopping

Press `Ctrl+C`. The feed and terminal dashboard stop cleanly.

---

## Validate the Setup

Run through these checks in order after starting the application.

### Step 1 — Health check

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{"status": "ok", "signals_recorded": 0}
```

If this fails: the server is not running. Check the terminal for startup errors.

---

### Step 2 — Confirm the active mode

```bash
curl http://localhost:8000/mode
```

Expected (simulate):

```json
{"mode": "simulate", "live_available": false}
```

Expected (live, credentials configured):

```json
{"mode": "live", "live_available": true}
```

---

### Step 3 — Confirm prices are flowing

Wait ~5 seconds after startup, then:

```bash
curl http://localhost:8000/prices
```

Expected:

```json
{
  "NIFTY50":   {"price": 22507.56, "open": 22507.56, "change_pct": 0.0},
  "BANKNIFTY": {"price": 48198.23, "open": 48198.23, "change_pct": 0.0}
}
```

If prices are empty `{}`: the tick feed has not started yet. Wait a few more seconds.

---

### Step 4 — Confirm signals are generating

In simulate mode, wait ~2 minutes for the warmup, then:

```bash
curl "http://localhost:8000/signals?limit=5"
```

Expected (example):

```json
[
  {
    "symbol": "BANKNIFTY",
    "timeframe": 60,
    "direction": "SELL",
    "score": -7,
    "price": 54043.56,
    "timestamp": "2026-05-20T07:37:00",
    "reasons": ["Evening Star", "RSI overbought (81.38)", "Above VWAP +4.46%"]
  }
]
```

---

### Step 5 — Open the dashboard

Navigate to **[http://localhost:8000](http://localhost:8000)** in a browser.

You should see:
- Price tickers updating for NIFTY50 and BANKNIFTY
- **SIM** badge lit in the header (blue) or **LIVE** (green)
- Signal cards appearing with BUY (green) / SELL (red) colour coding

---

### Step 6 — Run the test suite

```bash
.venv/bin/pytest -v
```

Expected output:

```
tests/test_patterns.py::test_doji_detected           PASSED
tests/test_patterns.py::test_bullish_engulfing        PASSED
tests/test_patterns.py::test_rsi_computed             PASSED
tests/test_patterns.py::test_volume_spike             PASSED
tests/test_patterns.py::test_ema_crossover            PASSED
tests/test_signal_engine.py::test_engine_emits_signal_on_strong_pattern PASSED
tests/test_signal_engine.py::test_no_signal_below_threshold             PASSED

7 passed in 0.55s
```

All 7 tests must pass before using the system.

---

### Step 7 — Toggle mode at runtime (UI)

In the dashboard header, click **SIM** or **LIVE**:
- **SIM** is always available.
- **LIVE** is only clickable when Kite credentials are present in `.env`.

Or test via API:

```bash
# Switch to live (requires credentials)
curl -X POST http://localhost:8000/mode \
     -H "Content-Type: application/json" \
     -d '{"mode": "live"}'

# Switch back to simulate
curl -X POST http://localhost:8000/mode \
     -H "Content-Type: application/json" \
     -d '{"mode": "simulate"}'
```

On mode switch, the candle store and price history reset automatically so old data from the previous source does not contaminate the new feed.

---

## Web Dashboard

Access at **http://localhost:8000**

### Header

| Element | Description |
|---------|-------------|
| **SIM / LIVE** toggle | Switches the data source at runtime |
| **SIM** badge (blue) | Currently in simulate mode |
| **LIVE** badge (green) | Currently in live Kite mode |
| **NEW SIGNAL** flash | Pulses briefly when a new signal arrives |
| Clock | Current IST time |

### Price tickers

Shows NIFTY50 and BANKNIFTY last price and percentage change from session open. Flashes green on uptick, red on downtick.

### Stats bar

| Stat | Description |
|------|-------------|
| Signals | Total signals recorded this session |
| Buy | Count of BUY signals |
| Sell | Count of SELL signals |
| Strong ≥6 | Signals with absolute score ≥ 6 |

### Signal feed

Each card shows:
- Direction badge: **▲ BUY** (green) or **▼ SELL** (red)
- Symbol, timeframe label (1m / 5m)
- Close price at signal time
- Signed score (e.g. `Score +9`)
- Timestamp
- Colour-coded reason tags:
  - Blue — EMA crossover
  - Gold — RSI
  - Purple — VWAP
  - Green — Volume spike
  - Grey — Candlestick pattern

### Filter tabs

Filter the feed by **All Signals**, **NIFTY 50**, or **BANK NIFTY**.

---

## REST API Reference

Base URL: `http://localhost:8000`

Interactive docs: `http://localhost:8000/docs` (Swagger UI auto-generated by FastAPI)

---

### `GET /health`

Server liveness check.

```bash
curl http://localhost:8000/health
```

```json
{"status": "ok", "signals_recorded": 143}
```

---

### `GET /mode`

Returns the active data source mode.

```bash
curl http://localhost:8000/mode
```

```json
{"mode": "simulate", "live_available": false}
```

| Field | Values |
|-------|--------|
| `mode` | `"simulate"` or `"live"` |
| `live_available` | `true` if Kite credentials are configured |

---

### `POST /mode`

Switch the data source at runtime.

```bash
curl -X POST http://localhost:8000/mode \
     -H "Content-Type: application/json" \
     -d '{"mode": "simulate"}'
```

```json
{"mode": "simulate"}
```

**Error responses:**

| Status | Reason |
|--------|--------|
| `400` | `mode` value not `"simulate"` or `"live"` |
| `400` | Requested `"live"` but no Kite credentials configured |

---

### `GET /signals`

Returns the most recent signals (up to the last 500 stored).

```bash
curl "http://localhost:8000/signals?limit=50"
```

Query parameters:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `limit` | `200` | Max number of signals to return |

Response — array of signal objects:

```json
[
  {
    "symbol":    "NIFTY50",
    "timeframe": 60,
    "direction": "BUY",
    "score":     9,
    "price":     22798.61,
    "timestamp": "2026-05-20T10:00:00",
    "reasons":   ["Three White Soldiers", "EMA CrossUp", "Below VWAP -7.27%"]
  }
]
```

| Field | Type | Description |
|-------|------|-------------|
| `symbol` | string | Instrument name, e.g. `"NIFTY50"` |
| `timeframe` | int | Candle size in seconds |
| `direction` | string | `"BUY"` or `"SELL"` |
| `score` | int | Signed score; `abs >= 4` to emit, `abs >= 6` = strong |
| `price` | float | Candle close price at signal time |
| `timestamp` | ISO 8601 | Candle open timestamp |
| `reasons` | string[] | Contributing conditions |

---

### `GET /signals/{symbol}`

Signals for a single instrument.

```bash
curl "http://localhost:8000/signals/NIFTY50?limit=20"
curl "http://localhost:8000/signals/BANKNIFTY"
```

Symbol matching is case-insensitive. Returns the same signal object structure as `/signals`.

---

### `GET /prices`

Current last-traded prices with session change.

```bash
curl http://localhost:8000/prices
```

```json
{
  "NIFTY50": {
    "price":      22840.72,
    "open":       22507.56,
    "change_pct": 1.48
  },
  "BANKNIFTY": {
    "price":      40703.33,
    "open":       48198.23,
    "change_pct": -15.55
  }
}
```

`open` is the first tick price received after startup (or after a mode switch). `change_pct` is `(price - open) / open × 100`.

---

### `GET /stats`

Aggregated signal counts for the current session.

```bash
curl http://localhost:8000/stats
```

```json
{"total": 143, "buy": 109, "sell": 34, "strong": 65}
```

| Field | Description |
|-------|-------------|
| `total` | All signals since startup or last mode switch |
| `buy` | BUY direction count |
| `sell` | SELL direction count |
| `strong` | Signals with `abs(score) >= 6` |

---

## Running Tests

```bash
# All tests
.venv/bin/pytest

# Verbose output
.venv/bin/pytest -v

# Single file
.venv/bin/pytest tests/test_patterns.py

# Single test
.venv/bin/pytest tests/test_patterns.py::test_bullish_engulfing

# With stdout (see print output)
.venv/bin/pytest -s
```

### Test coverage

| Test file | What it covers |
|-----------|---------------|
| `tests/test_patterns.py` | Doji, Bullish Engulfing detection; RSI computation; Volume spike; EMA crossover presence |
| `tests/test_signal_engine.py` | Engine silences signals below 22-candle warmup; candle store accumulates correctly |

Tests do not require a running server or any credentials.

---

## Project Structure

```
scalp-trading/
├── main.py                    # Entry point; wires pipeline, starts server + dashboard
├── requirements.txt
├── .env.example               # Credential template
├── conftest.py                # pytest sys.path fix
│
├── config/
│   └── settings.py            # Pydantic settings loaded from .env
│
├── data/
│   ├── candle_aggregator.py   # Converts ticks → OHLCV candles (multi-timeframe)
│   ├── candle_store.py        # Rolling in-memory store (last 200 candles per series)
│   ├── feed.py                # Zerodha KiteTicker WebSocket client
│   └── simulator.py           # Regime-based tick simulator (10× speed)
│
├── patterns/
│   ├── candlestick.py         # 8 candlestick pattern detectors
│   └── indicators.py          # EMA crossover, RSI, VWAP, volume spike
│
├── signals/
│   ├── engine.py              # Scoring engine; emits Signal dataclass
│   └── api.py                 # FastAPI app; /signals /prices /stats /mode endpoints
│
├── dashboard/
│   ├── console.py             # Rich terminal live table
│   └── static/index.html      # Single-page web dashboard
│
└── tests/
    ├── test_patterns.py
    └── test_signal_engine.py
```

---

## Troubleshooting

### Server won't start — port already in use

```bash
# Find and kill the process using port 8000
fuser -k 8000/tcp

# Or use a different port
python main.py --port 9000
```

### No prices appearing after startup

- Simulate mode: prices populate within 1–2 seconds. If still empty after 10 seconds, check the terminal for exceptions.
- Live mode: verify the access token is valid. Kite access tokens expire at midnight IST and must be regenerated daily.

### Signals not appearing (simulate mode)

The engine requires 22 closed candles before it scores. At 10× speed with 60-second candles, this takes about 2.2 real minutes. Check the signal count at `/health` — if `signals_recorded` stays 0 after 5 minutes, there is likely an exception in the scoring path visible in the terminal log.

### Signals not appearing (live mode)

- Confirm the watchlist symbols exist in the NSE instrument list returned by `kite.instruments("NSE")`.
- NSE market hours are 09:15–15:30 IST, Monday–Friday. No ticks outside those hours.
- The 5-minute candle warmup takes 110 minutes. Use the 1-minute endpoint filter to see earlier signals.

### Tests fail with `ModuleNotFoundError`

Ensure you run `pytest` from the project root (where `conftest.py` lives) and with the virtual environment active:

```bash
cd /path/to/scalp-trading
.venv/bin/pytest
```

### Live mode unavailable after adding credentials

Restart the application. The `live_available` flag is set once at startup based on whether credentials are present in the environment.

### Kite `TokenException` or `403` on startup

The access token has expired. Generate a new one (see [Configuration → Kite access token](#kite-access-token)) and update `.env`, then restart.
