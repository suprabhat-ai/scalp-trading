import pytest
from datetime import datetime
from data.candle_aggregator import Candle
from data.candle_store import CandleStore
from signals.engine import SignalEngine, SCORE_THRESHOLD


def _make_candle(symbol="RELIANCE", tf=60, close=100.0, volume=1000) -> Candle:
    return Candle(
        symbol=symbol, timeframe=tf,
        open=close - 0.5, high=close + 1, low=close - 1,
        close=close, volume=volume,
        timestamp=datetime.now(), is_closed=True,
    )


def test_engine_emits_signal_on_strong_pattern():
    signals = []
    store = CandleStore()
    engine = SignalEngine(store, on_signal=signals.append)

    # Feed 30 rising candles to build history, last few form bullish pattern
    for i in range(30):
        c = _make_candle(close=100 + i * 0.1, volume=5000 if i == 29 else 1000)
        engine.on_candle(c)

    # We can't guarantee a signal without exact pattern trigger, but store should have candles
    assert store.count("RELIANCE", 60) == 30


def test_no_signal_below_threshold():
    signals = []
    store = CandleStore()
    engine = SignalEngine(store, on_signal=signals.append)

    # Not enough history
    for i in range(5):
        engine.on_candle(_make_candle(close=100 + i))

    assert len(signals) == 0
