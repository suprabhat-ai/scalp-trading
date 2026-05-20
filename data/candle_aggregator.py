"""
Aggregates raw tick data from Kite WebSocket into OHLCV candles
for multiple timeframes simultaneously.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import time


@dataclass
class Candle:
    symbol: str
    timeframe: int  # seconds
    open: float
    high: float
    low: float
    close: float
    volume: int
    timestamp: datetime
    is_closed: bool = False


@dataclass
class _CandleBuffer:
    open: float = 0.0
    high: float = 0.0
    low: float = float("inf")
    close: float = 0.0
    volume: int = 0
    start_ts: int = 0


class CandleAggregator:
    """Converts tick stream into closed OHLCV candles per timeframe."""

    def __init__(self, timeframes: list[int], on_candle_closed):
        self._timeframes = timeframes
        self._on_candle_closed = on_candle_closed
        # {symbol: {timeframe: _CandleBuffer}}
        self._buffers: dict[str, dict[int, _CandleBuffer]] = defaultdict(
            lambda: {tf: _CandleBuffer() for tf in timeframes}
        )

    def on_tick(self, symbol: str, ltp: float, volume: int, ts: int | None = None):
        now = ts or int(time.time())
        for tf in self._timeframes:
            buf = self._buffers[symbol][tf]
            bucket = (now // tf) * tf

            if buf.start_ts == 0:
                self._init_buffer(buf, ltp, volume, bucket)
                return

            if bucket != buf.start_ts:
                # Current candle closed — emit and start new one
                candle = Candle(
                    symbol=symbol,
                    timeframe=tf,
                    open=buf.open,
                    high=buf.high,
                    low=buf.low,
                    close=buf.close,
                    volume=buf.volume,
                    timestamp=datetime.fromtimestamp(buf.start_ts),
                    is_closed=True,
                )
                self._on_candle_closed(candle)
                self._init_buffer(buf, ltp, volume, bucket)
            else:
                buf.high = max(buf.high, ltp)
                buf.low = min(buf.low, ltp)
                buf.close = ltp
                buf.volume += volume

    def reset(self):
        """Clear all in-progress candle buffers (call when switching data sources)."""
        self._buffers.clear()

    @staticmethod
    def _init_buffer(buf: _CandleBuffer, price: float, volume: int, bucket: int):
        buf.open = price
        buf.high = price
        buf.low = price
        buf.close = price
        buf.volume = volume
        buf.start_ts = bucket
