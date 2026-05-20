# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies (uses .venv)
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt

# Run in simulation mode (no API keys required)
python main.py --simulate

# Run in live mode (requires .env with Kite credentials)
python main.py

# Change the dashboard/API port (default 8000)
python main.py --simulate --port 8080

# Run all tests
.venv/bin/pytest

# Run a single test file
.venv/bin/pytest tests/test_patterns.py

# Run a single test by name
.venv/bin/pytest tests/test_patterns.py::test_bullish_engulfing
```

## Environment Setup

Copy `.env.example` to `.env` and populate with Zerodha Kite credentials:
- `KITE_API_KEY`, `KITE_API_SECRET`, `KITE_ACCESS_TOKEN`

Credentials are only needed for live mode; `--simulate` works without them.

## Architecture

The system is a real-time scalp trading signal engine for NSE instruments (primarily NIFTY50, BANKNIFTY). Data flows through a pipeline:

```
Tick source → CandleAggregator → SignalEngine → callbacks
                                      ↓
                              CandleStore (rolling 200 candles)
                                      ↓
                         patterns/candlestick + patterns/indicators
```

**`data/feed.py` (`KiteFeed`)** — Zerodha Kite WebSocket client. Subscribes to instruments in `MODE_FULL`, maps instrument tokens to symbols, forwards ticks to `CandleAggregator`.

**`data/simulator.py` (`TickSimulator`)** — Drop-in replacement for `KiteFeed` in `--simulate` mode. Emits random-walk prices at 1 Hz with realistic intraday volatility.

**`data/candle_aggregator.py` (`CandleAggregator`)** — Converts raw ticks into OHLCV candles across multiple timeframes simultaneously. Uses epoch-aligned time buckets (e.g., `(ts // 60) * 60` for 1m). Fires `on_candle_closed` callback on bucket transition.

**`data/candle_store.py` (`CandleStore`)** — In-memory rolling store of the last 200 closed candles per `(symbol, timeframe)` pair. Provides `get_df()` to return a pandas DataFrame for pattern/indicator computation.

**`patterns/candlestick.py`** — Detects 8 classic patterns (Doji, Hammer, Shooting Star, Engulfing, Morning/Evening Star, Three White Soldiers/Black Crows) on the last 1–3 candles. Each returns `{pattern, direction, strength}`.

**`patterns/indicators.py`** — Computes EMA crossover (9/21), RSI (14), session VWAP, and volume spike on the full candle DataFrame. Returns a flat dict of named values.

**`signals/engine.py` (`SignalEngine`)** — Combines pattern strengths and indicator signals into a score. Emits `Signal(direction=BUY|SELL, score, reasons)` only when `abs(score) >= SCORE_THRESHOLD` (currently 4). Volume spikes amplify existing directional score (up to +3).

**`signals/api.py`** — FastAPI app with endpoints `/signals`, `/signals/{symbol}`, `/prices`, `/stats`, `/health`. Keeps a rolling deque of the last 500 signals. Serves `dashboard/static/index.html` at `/`.

**`dashboard/console.py` (`ConsoleDashboard`)** — Rich terminal live table showing the last 30 signals with color-coded BUY/SELL rows.

**`config/settings.py`** — Pydantic `Settings` loaded from `.env`. Key tuning parameters: `timeframes` (default `[60, 300]` seconds), `watchlist`, `rsi_oversold/overbought`, `vwap_deviation_pct`, `volume_spike_multiplier`, `ema_fast/slow`.

## Key Design Decisions

- `CandleAggregator` processes each timeframe independently per tick, so a single tick can close candles on multiple timeframes at once.
- `SignalEngine` requires at least 22 candles of history before scoring (guards against cold-start false signals).
- The FastAPI server runs in a daemon thread; the main thread blocks on `time.sleep(1)` and handles `KeyboardInterrupt` for graceful shutdown.
- `signals/api.py` state (`_history`, `_prices`) is module-level; it is imported and mutated by `main.py` via `signal_api.record()` and `signal_api.track_price()`.
