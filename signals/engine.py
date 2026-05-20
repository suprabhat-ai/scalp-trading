"""
Signal engine — combines candlestick patterns + indicators into a
scored BUY/SELL/NEUTRAL signal every time a candle closes.

Scoring:
  Each bullish trigger adds +weight, bearish adds -weight.
  Final score → BUY (>= threshold), SELL (<= -threshold), else NEUTRAL.
"""
from dataclasses import dataclass, field
from datetime import datetime
from data.candle_store import CandleStore
from data.candle_aggregator import Candle
from patterns import candlestick, indicators

SCORE_THRESHOLD = 4   # minimum score to emit a signal


@dataclass
class Signal:
    symbol: str
    timeframe: int
    direction: str           # BUY | SELL | NEUTRAL
    score: int
    price: float
    timestamp: datetime
    reasons: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        tf_label = f"{self.timeframe // 60}m" if self.timeframe >= 60 else f"{self.timeframe}s"
        reasons = ", ".join(self.reasons)
        return (
            f"[{self.timestamp:%H:%M:%S}] {self.direction:4s} {self.symbol} "
            f"@ {self.price:.2f}  [{tf_label}] score={self.score}  ({reasons})"
        )


class SignalEngine:
    def __init__(self, store: CandleStore, on_signal=None):
        self._store = store
        self._on_signal = on_signal  # callback(Signal)

    def on_candle(self, candle: Candle):
        """Called by the aggregator when a candle closes."""
        self._store.add(candle)
        df = self._store.get_df(candle.symbol, candle.timeframe)
        if df.empty or len(df) < 22:  # need enough history
            return

        score = 0
        reasons: list[str] = []

        # ── candlestick patterns ──────────────────────────────────────────
        for pat in candlestick.detect(df):
            weight = pat["strength"]
            if pat["direction"] == "bullish":
                score += weight
                reasons.append(pat["pattern"])
            elif pat["direction"] == "bearish":
                score -= weight
                reasons.append(pat["pattern"])

        # ── indicator signals ─────────────────────────────────────────────
        ind = indicators.compute_all(df)

        if ind.get("ema_crossed_up"):
            score += 3
            reasons.append("EMA CrossUp")
        if ind.get("ema_crossed_down"):
            score -= 3
            reasons.append("EMA CrossDown")

        if ind.get("rsi_oversold"):
            score += 2
            reasons.append(f"RSI oversold ({ind.get('rsi')})")
        if ind.get("rsi_overbought"):
            score -= 2
            reasons.append(f"RSI overbought ({ind.get('rsi')})")

        if ind.get("volume_spike"):
            # Volume spike amplifies direction already set
            ratio = ind.get("volume_ratio", 1)
            boost = min(int(ratio), 3)
            score = score + boost if score > 0 else score - boost
            reasons.append(f"VolSpike {ratio}x")

        if ind.get("vwap_extended"):
            dev = ind.get("vwap_deviation_pct", 0)
            if dev < 0:          # price well below VWAP → mean-reversion buy
                score += 2
                reasons.append(f"Below VWAP {dev:.2f}%")
            else:                # price well above VWAP → mean-reversion sell
                score -= 2
                reasons.append(f"Above VWAP +{dev:.2f}%")

        # ── emit signal ───────────────────────────────────────────────────
        if abs(score) < SCORE_THRESHOLD:
            return

        direction = "BUY" if score > 0 else "SELL"
        signal = Signal(
            symbol=candle.symbol,
            timeframe=candle.timeframe,
            direction=direction,
            score=score,
            price=candle.close,
            timestamp=candle.timestamp,
            reasons=reasons,
        )
        if self._on_signal:
            self._on_signal(signal)
