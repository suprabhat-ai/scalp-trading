"""
In-memory rolling candle store. Keeps the last N closed candles
per (symbol, timeframe) for pattern detection.
"""
from collections import defaultdict, deque
import pandas as pd
from data.candle_aggregator import Candle

MAX_CANDLES = 200  # rolling window per series


class CandleStore:
    def __init__(self, max_candles: int = MAX_CANDLES):
        self._max = max_candles
        # {(symbol, timeframe): deque[Candle]}
        self._store: dict[tuple, deque] = defaultdict(lambda: deque(maxlen=self._max))

    def add(self, candle: Candle):
        self._store[(candle.symbol, candle.timeframe)].append(candle)

    def get_df(self, symbol: str, timeframe: int) -> pd.DataFrame:
        candles = list(self._store[(symbol, timeframe)])
        if not candles:
            return pd.DataFrame()
        return pd.DataFrame([
            {
                "timestamp": c.timestamp,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in candles
        ]).set_index("timestamp")

    def latest(self, symbol: str, timeframe: int) -> Candle | None:
        buf = self._store[(symbol, timeframe)]
        return buf[-1] if buf else None

    def count(self, symbol: str, timeframe: int) -> int:
        return len(self._store[(symbol, timeframe)])

    def clear(self):
        self._store.clear()
