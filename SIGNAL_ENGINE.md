# Signal Engine — Technical Reference

How signals are generated, what conditions trigger them, and how frequently they fire.

---

## Overview

Every time a candle closes, the `SignalEngine` runs a scoring pass over that candle's history. Each bullish condition adds a positive weight; each bearish condition subtracts. If the total score clears a minimum threshold the engine emits a `Signal` object with direction **BUY** or **SELL**.

```
Tick stream
  └─► CandleAggregator   (builds OHLCV candles per timeframe)
        └─► SignalEngine  (scores patterns + indicators on each closed candle)
              └─► Signal  (emitted when |score| ≥ 4)
```

---

## Timeframes

Signals are evaluated independently on each configured timeframe.

| Timeframe | Default | Candle closes every |
|-----------|---------|---------------------|
| 1-minute  | 60 s    | 60 real seconds (6 s in sim mode) |
| 5-minute  | 300 s   | 300 real seconds (30 s in sim mode) |

Both timeframes run simultaneously. The same price move can produce a 1m signal, a 5m signal, or both. Configured in `config/settings.py → timeframes`.

---

## Warmup Requirement

The engine silently drops candles until at least **22 candles** of history exist for a `(symbol, timeframe)` pair. This guards against false signals during cold start.

- **Live mode:** 22 minutes for 1m candles, 110 minutes for 5m candles.
- **Simulate mode (10× speed):** ~2.2 minutes for 1m candles, ~11 minutes for 5m candles.

```python
# signals/engine.py
if df.empty or len(df) < 22:
    return
```

---

## Scoring Model

Each condition below contributes a weight to a running `score` integer. At the end:

| Condition | Threshold | Direction |
|-----------|-----------|-----------|
| `score >= +4` | emit **BUY** signal | bullish |
| `score <= -4` | emit **SELL** signal | bearish |
| `-3 ≤ score ≤ +3` | no signal emitted | — |

`SCORE_THRESHOLD = 4` is defined as a constant in `signals/engine.py`.

---

## Conditions

### 1. Candlestick Patterns (`patterns/candlestick.py`)

Detected on the last 1–3 closed candles. Each pattern adds or subtracts its **strength** from the score.

| Pattern | Direction | Strength | Candles checked |
|---------|-----------|----------|-----------------|
| Doji | neutral | +1 / −1 | last 1 |
| Hammer | bullish | +2 | last 1 |
| Shooting Star | bearish | −2 | last 1 |
| Bullish Engulfing | bullish | +3 | last 2 |
| Bearish Engulfing | bearish | −3 | last 2 |
| Morning Star | bullish | +3 | last 3 |
| Evening Star | bearish | −3 | last 3 |
| Three White Soldiers | bullish | +4 | last 3 |
| Three Black Crows | bearish | −4 | last 3 |

**Detection rules in detail:**

- **Doji** — body/range < 10% (tiny body relative to the full wick span).
- **Hammer** — lower shadow ≥ 2× body, upper shadow ≤ 10% of range.
- **Shooting Star** — upper shadow ≥ 2× body, lower shadow ≤ 10% of range.
- **Engulfing** — current body strictly larger than previous body; direction reverses; current close/open fully engulfs the previous close/open.
- **Morning Star** — candle A bearish; candle B body < 30% of A's body (indecision); candle C bullish and closes above midpoint of A.
- **Evening Star** — candle A bullish; candle B body < 30% of A's body; candle C bearish and closes below midpoint of A.
- **Three White Soldiers** — three consecutive bullish candles with each close higher than the previous.
- **Three Black Crows** — three consecutive bearish candles with each close lower than the previous.

Multiple patterns can fire on the same candle and their scores accumulate.

---

### 2. EMA Crossover (`patterns/indicators.py → _ema_crossover`)

Compares a fast and slow exponential moving average of the closing prices.

| Event | Score | Label |
|-------|-------|-------|
| Fast EMA crosses **above** slow EMA | **+3** | `EMA CrossUp` |
| Fast EMA crosses **below** slow EMA | **−3** | `EMA CrossDown` |

Periods are configurable (`config/settings.py`):

```
ema_fast = 9    # default
ema_slow = 21   # default
```

A crossover is detected when the relationship between the two EMAs reverses between the second-to-last and last candle:

```
crossed_up   = ema_fast[-2] < ema_slow[-2]  AND  ema_fast[-1] > ema_slow[-1]
crossed_down = ema_fast[-2] > ema_slow[-2]  AND  ema_fast[-1] < ema_slow[-1]
```

Requires at least `ema_slow` (21) candles of history.

---

### 3. RSI (`patterns/indicators.py → _rsi`)

14-period Wilder RSI computed on closing prices.

| Condition | Score | Label |
|-----------|-------|-------|
| RSI < 30 (oversold) | **+2** | `RSI oversold (xx.xx)` |
| RSI > 70 (overbought) | **−2** | `RSI overbought (xx.xx)` |

Thresholds are configurable:

```
rsi_oversold   = 30.0   # default
rsi_overbought = 70.0   # default
```

Requires at least 15 candles (period + 1).

---

### 4. Volume Spike (`patterns/indicators.py → _volume_spike`)

Compares the current candle's volume against the 20-candle rolling average (excluding the current candle).

| Condition | Effect | Label |
|-----------|--------|-------|
| `current_volume / avg_volume >= 2.0` | Amplifies existing direction score by `min(ratio, 3)` | `VolSpike x.xx` |

The amplification is applied **in the same direction as the existing score**, never reverses it:

```python
boost = min(int(ratio), 3)
score = score + boost if score > 0 else score - boost
```

So a volume spike alone cannot trigger a signal — it requires other conditions to already establish a directional score.

Threshold configurable: `volume_spike_multiplier = 2.0`.

---

### 5. VWAP Deviation (`patterns/indicators.py → _vwap`)

Session VWAP is computed from the start of the calendar day using `(high + low + close) / 3 × volume`, cumulative.

| Condition | Score | Label |
|-----------|-------|-------|
| Price > VWAP by more than 0.5% | **−2** | `Above VWAP +x.xx%` |
| Price < VWAP by more than 0.5% | **+2** | `Below VWAP -x.xx%` |

This is a **mean-reversion** signal: price far above VWAP is a sell pressure, price far below is a buy pressure.

Threshold configurable: `vwap_deviation_pct = 0.5`.

---

## Maximum Possible Score

| Source | Max bullish | Max bearish |
|--------|------------|-------------|
| Candlestick patterns | +4 (Three White Soldiers) | −4 (Three Black Crows) |
| EMA crossover | +3 | −3 |
| RSI | +2 | −2 |
| Volume spike amplification | +3 | −3 |
| VWAP deviation | +2 | −2 |
| **Total** | **+14** | **−14** |

A signal with `|score| ≥ 6` is classified as **Strong** in the dashboard stats.

---

## Signal Frequency

### Live Mode

Signals depend entirely on actual market conditions. Typical activity for NIFTY50 and BANKNIFTY during an active NSE trading session:

| Scenario | Approximate rate |
|----------|-----------------|
| Quiet trending day | 2–5 signals/hour across both symbols |
| Volatile open (9:15–10:00 IST) | 5–10 signals |
| Both timeframes firing simultaneously | Uncommon; requires strong move |
| Strong signals (score ≥ 6) | ~20–30% of all signals |

### Simulate Mode

The simulator runs at **10× real time** with regime-based price movement:

| Parameter | Value |
|-----------|-------|
| Tick rate | 10 ticks/real-second (1 tick = 1 simulated second) |
| Regime duration | 90–240 simulated seconds per regime |
| Warmup time (1m candles) | ~2.2 real minutes |
| Observed signal rate after warmup | ~3–8 signals/real-minute |

Regime transitions drive most signals. At a BULL→BEAR transition the price reverses sharply, which triggers EMA crossdowns, RSI overbought conditions, and bearish candlestick patterns together — often producing scores of 7–10 in a single candle evaluation.

---

## Simulator Regimes

The tick simulator cycles through four market states per symbol independently.

| Regime | Drift/tick | Noise/tick | Volume base | Spike chance |
|--------|-----------|-----------|-------------|-------------|
| BULL | +0.018% | ±0.015% | 1,500–3,000 | 4% |
| BEAR | −0.018% | ±0.015% | 1,500–3,000 | 4% |
| SIDEWAYS | 0% | ±0.006% | 500–1,000 | 1% |
| VOLATILE | 0% | ±0.05% | 3,000–6,000 | 12% |

- **Drift** is a deterministic per-tick price push in the regime direction.
- **Noise** is a Gaussian random walk layered on top.
- Volume spikes are also forced on the last 2 ticks before a regime transition.

Transition weights (higher weight = more likely next state):

```
BULL     → BULL(2×), BEAR, SIDEWAYS, VOLATILE
BEAR     → BEAR(2×), BULL, SIDEWAYS, VOLATILE
SIDEWAYS → SIDEWAYS(2×), BULL, BEAR
VOLATILE → BULL, BEAR, SIDEWAYS
```

---

## Signal Object Structure

```python
@dataclass
class Signal:
    symbol:    str        # e.g. "NIFTY50"
    timeframe: int        # seconds, e.g. 60 or 300
    direction: str        # "BUY" | "SELL"
    score:     int        # signed integer, |score| >= 4
    price:     float      # candle close price
    timestamp: datetime   # candle open timestamp (not emission time)
    reasons:   list[str]  # e.g. ["EMA CrossUp", "RSI oversold (28.4)", "VolSpike 3.1x"]
```

---

## Configuration Reference (`config/settings.py`)

| Setting | Default | Effect |
|---------|---------|--------|
| `timeframes` | `[60, 300]` | Candle sizes in seconds |
| `watchlist` | `["NSE:NIFTY50", "NSE:BANKNIFTY"]` | Instruments to watch |
| `ema_fast` | `9` | Fast EMA period |
| `ema_slow` | `21` | Slow EMA period |
| `rsi_oversold` | `30.0` | RSI level for bullish signal |
| `rsi_overbought` | `70.0` | RSI level for bearish signal |
| `vwap_deviation_pct` | `0.5` | % away from VWAP to trigger |
| `volume_spike_multiplier` | `2.0` | Volume ratio threshold for spike |
