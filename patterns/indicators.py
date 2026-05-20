"""
Compute VWAP, EMA crossovers, RSI, and volume spike on a candle DataFrame.
All functions return a dict of named values appended to the latest row.
"""
import pandas as pd
import numpy as np
from config import settings


def compute_all(df: pd.DataFrame) -> dict:
    """Return a flat dict of all indicator values for the latest candle."""
    if len(df) < 2:
        return {}
    out = {}
    out.update(_ema_crossover(df))
    out.update(_rsi(df))
    out.update(_vwap(df))
    out.update(_volume_spike(df))
    return out


# ── indicators ───────────────────────────────────────────────────────────────

def _ema_crossover(df: pd.DataFrame) -> dict:
    fast = settings.ema_fast
    slow = settings.ema_slow
    if len(df) < slow:
        return {}
    ema_f = df["close"].ewm(span=fast, adjust=False).mean()
    ema_s = df["close"].ewm(span=slow, adjust=False).mean()
    crossed_up = ema_f.iloc[-2] < ema_s.iloc[-2] and ema_f.iloc[-1] > ema_s.iloc[-1]
    crossed_down = ema_f.iloc[-2] > ema_s.iloc[-2] and ema_f.iloc[-1] < ema_s.iloc[-1]
    return {
        f"ema_{fast}": round(ema_f.iloc[-1], 2),
        f"ema_{slow}": round(ema_s.iloc[-1], 2),
        "ema_crossed_up": crossed_up,
        "ema_crossed_down": crossed_down,
    }


def _rsi(df: pd.DataFrame, period: int = 14) -> dict:
    if len(df) < period + 1:
        return {}
    delta = df["close"].diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.where(loss != 0, other=np.inf)
    rsi = 100 - (100 / (1 + rs))
    val = round(float(rsi.iloc[-1]), 2)
    return {
        "rsi": val,
        "rsi_oversold": val < settings.rsi_oversold,
        "rsi_overbought": val > settings.rsi_overbought,
    }


def _vwap(df: pd.DataFrame) -> dict:
    """Session VWAP (resets each day based on index date)."""
    today = df.index[-1].date() if hasattr(df.index[-1], "date") else None
    if today is None:
        return {}
    session = df[df.index.map(lambda x: x.date()) == today].copy()
    if session.empty:
        return {}
    tp = (session["high"] + session["low"] + session["close"]) / 3
    vwap = (tp * session["volume"]).cumsum() / session["volume"].cumsum()
    last_vwap = vwap.iloc[-1]
    last_close = df["close"].iloc[-1]
    dev_pct = ((last_close - last_vwap) / last_vwap) * 100
    return {
        "vwap": round(last_vwap, 2),
        "vwap_deviation_pct": round(dev_pct, 3),
        "price_above_vwap": last_close > last_vwap,
        "vwap_extended": abs(dev_pct) > settings.vwap_deviation_pct,
    }


def _volume_spike(df: pd.DataFrame, lookback: int = 20) -> dict:
    if len(df) < lookback + 1:
        return {}
    avg_vol = df["volume"].iloc[-(lookback + 1):-1].mean()
    curr_vol = df["volume"].iloc[-1]
    ratio = curr_vol / avg_vol if avg_vol > 0 else 0
    return {
        "volume": int(curr_vol),
        "avg_volume": round(avg_vol, 0),
        "volume_ratio": round(ratio, 2),
        "volume_spike": ratio >= settings.volume_spike_multiplier,
    }
