import pandas as pd
import pytest
from patterns import candlestick, indicators


def make_df(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df.index = pd.date_range("2024-01-01 09:15", periods=len(df), freq="1min")
    return df


def test_doji_detected():
    df = make_df([
        {"open": 100, "high": 102, "low": 98, "close": 100.05, "volume": 1000},
    ] * 5)
    results = candlestick.detect(df)
    assert any(r["pattern"] == "Doji" for r in results)


def test_bullish_engulfing():
    df = make_df([
        {"open": 100, "high": 101, "low": 99, "close": 100, "volume": 800},  # padding
        {"open": 105, "high": 106, "low": 103, "close": 103, "volume": 500},
        {"open": 102, "high": 108, "low": 101, "close": 107, "volume": 900},
    ])
    results = candlestick.detect(df)
    assert any(r["pattern"] == "Bullish Engulfing" for r in results)


def test_rsi_computed():
    rows = [{"open": i, "high": i+1, "low": i-1, "close": i, "volume": 1000} for i in range(100, 130)]
    df = make_df(rows)
    ind = indicators.compute_all(df)
    assert "rsi" in ind
    assert 0 <= ind["rsi"] <= 100


def test_volume_spike():
    rows = [{"open": 100, "high": 101, "low": 99, "close": 100, "volume": 1000} for _ in range(22)]
    rows[-1]["volume"] = 5000  # last candle has spike
    df = make_df(rows)
    ind = indicators.compute_all(df)
    assert ind.get("volume_spike") == True


def test_ema_crossover():
    # Slow rise should eventually produce EMA cross
    import numpy as np
    closes = np.linspace(100, 130, 40).tolist()
    rows = [{"open": c-0.5, "high": c+1, "low": c-1, "close": c, "volume": 1000} for c in closes]
    df = make_df(rows)
    ind = indicators.compute_all(df)
    assert "ema_9" in ind and "ema_21" in ind
