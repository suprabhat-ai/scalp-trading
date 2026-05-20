"""
Regime-based tick simulator. Alternates between BULL / BEAR / SIDEWAYS / VOLATILE
market states to produce realistic price series that trigger EMA crossovers, RSI
extremes, volume spikes, and candlestick patterns.

Runs at SPEED x real-time (default 10x), so a 60-second candle closes every
6 real seconds and the 22-candle warmup completes in ~2 minutes.
"""
import math
import random
import time
import threading
from data.candle_aggregator import CandleAggregator

SPEED = 10  # simulated seconds per real second

_STARTING_PRICES = {
    "NIFTY50":   22_500.0,
    "BANKNIFTY": 48_200.0,
}

# Per-tick drift and noise for each regime (as fraction of price)
_REGIMES = {
    "BULL":     dict(drift= 0.00018, noise=0.00015, vol_base=3000, spike_p=0.04),
    "BEAR":     dict(drift=-0.00018, noise=0.00015, vol_base=3000, spike_p=0.04),
    "SIDEWAYS": dict(drift= 0.0,     noise=0.00006, vol_base=1000, spike_p=0.01),
    "VOLATILE": dict(drift= 0.0,     noise=0.00050, vol_base=6000, spike_p=0.12),
}

# Weighted next-regime choices
_TRANSITIONS = {
    "BULL":     ["BEAR", "SIDEWAYS", "VOLATILE", "BULL", "BULL"],
    "BEAR":     ["BULL", "SIDEWAYS", "VOLATILE", "BEAR", "BEAR"],
    "SIDEWAYS": ["BULL", "BEAR", "SIDEWAYS", "SIDEWAYS"],
    "VOLATILE": ["BULL", "BEAR", "SIDEWAYS"],
}

# Regime lasts this many simulated seconds (= ticks at 1 tick/sim-second)
_REGIME_DURATION = (90, 240)


class TickSimulator:
    def __init__(self, aggregator: CandleAggregator, symbols: list[str], on_price=None):
        self._agg      = aggregator
        self._symbols  = symbols
        self._on_price = on_price
        self._running  = False

        now = int(time.time())
        self._state = {
            s: dict(
                price    = _STARTING_PRICES.get(s, random.uniform(500, 3000)),
                regime   = random.choice(["BULL", "BEAR"]),
                ticks_left = random.randint(*_REGIME_DURATION),
                sim_ts   = now,
            )
            for s in symbols
        }

    def _tick(self, sym: str):
        st = self._state[sym]
        r  = _REGIMES[st["regime"]]

        # price move: regime drift + gaussian noise
        drift = st["price"] * r["drift"]
        noise = st["price"] * random.gauss(0, r["noise"])
        st["price"] = max(100.0, st["price"] + drift + noise)

        # volume: base range with occasional spikes at regime transitions
        spike = random.random() < r["spike_p"] or st["ticks_left"] <= 2
        volume = (
            random.randint(10_000, 25_000) if spike
            else random.randint(int(r["vol_base"] * 0.5), r["vol_base"])
        )

        self._agg.on_tick(sym, round(st["price"], 2), volume, st["sim_ts"])
        if self._on_price:
            self._on_price(sym, round(st["price"], 2))

        st["sim_ts"] += 1
        st["ticks_left"] -= 1
        if st["ticks_left"] <= 0:
            st["regime"]     = random.choice(_TRANSITIONS[st["regime"]])
            st["ticks_left"] = random.randint(*_REGIME_DURATION)

    def _loop(self):
        interval = 1.0 / SPEED
        while self._running:
            for sym in self._symbols:
                self._tick(sym)
            time.sleep(interval)

    def start(self):
        self._running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self):
        self._running = False
