"""
Classic candlestick pattern detection on the last few candles.
Returns pattern name and direction (bullish/bearish) or None.
"""
import pandas as pd


def _body(df: pd.DataFrame, i: int) -> float:
    return abs(df["close"].iloc[i] - df["open"].iloc[i])


def _range(df: pd.DataFrame, i: int) -> float:
    return df["high"].iloc[i] - df["low"].iloc[i]


def _is_bullish(df: pd.DataFrame, i: int) -> bool:
    return df["close"].iloc[i] > df["open"].iloc[i]


def detect(df: pd.DataFrame) -> list[dict]:
    """
    Run all candlestick detectors on df.
    Returns list of {pattern, direction, strength} dicts.
    """
    if len(df) < 3:
        return []
    results = []
    for fn in [
        _doji, _hammer, _shooting_star,
        _engulfing, _morning_star, _evening_star,
        _three_white_soldiers, _three_black_crows,
    ]:
        hit = fn(df)
        if hit:
            results.append(hit)
    return results


# ── individual pattern detectors ────────────────────────────────────────────

def _doji(df: pd.DataFrame) -> dict | None:
    i = -1
    body = _body(df, i)
    rng = _range(df, i)
    if rng == 0:
        return None
    if body / rng < 0.1:  # tiny body = doji
        return {"pattern": "Doji", "direction": "neutral", "strength": 1}
    return None


def _hammer(df: pd.DataFrame) -> dict | None:
    i = -1
    body = _body(df, i)
    rng = _range(df, i)
    if rng == 0 or body == 0:
        return None
    lower_shadow = min(df["open"].iloc[i], df["close"].iloc[i]) - df["low"].iloc[i]
    upper_shadow = df["high"].iloc[i] - max(df["open"].iloc[i], df["close"].iloc[i])
    if lower_shadow >= 2 * body and upper_shadow <= 0.1 * rng:
        return {"pattern": "Hammer", "direction": "bullish", "strength": 2}
    return None


def _shooting_star(df: pd.DataFrame) -> dict | None:
    i = -1
    body = _body(df, i)
    rng = _range(df, i)
    if rng == 0 or body == 0:
        return None
    upper_shadow = df["high"].iloc[i] - max(df["open"].iloc[i], df["close"].iloc[i])
    lower_shadow = min(df["open"].iloc[i], df["close"].iloc[i]) - df["low"].iloc[i]
    if upper_shadow >= 2 * body and lower_shadow <= 0.1 * rng:
        return {"pattern": "Shooting Star", "direction": "bearish", "strength": 2}
    return None


def _engulfing(df: pd.DataFrame) -> dict | None:
    if len(df) < 2:
        return None
    prev, curr = -2, -1
    prev_body = _body(df, prev)
    curr_body = _body(df, curr)
    if curr_body <= prev_body:
        return None
    if not _is_bullish(df, prev) and _is_bullish(df, curr):
        if df["close"].iloc[curr] > df["open"].iloc[prev] and df["open"].iloc[curr] < df["close"].iloc[prev]:
            return {"pattern": "Bullish Engulfing", "direction": "bullish", "strength": 3}
    if _is_bullish(df, prev) and not _is_bullish(df, curr):
        if df["close"].iloc[curr] < df["open"].iloc[prev] and df["open"].iloc[curr] > df["close"].iloc[prev]:
            return {"pattern": "Bearish Engulfing", "direction": "bearish", "strength": 3}
    return None


def _morning_star(df: pd.DataFrame) -> dict | None:
    if len(df) < 3:
        return None
    a, b, c = -3, -2, -1
    if not _is_bullish(df, a) and _body(df, b) < 0.3 * _body(df, a) and _is_bullish(df, c):
        if df["close"].iloc[c] > (df["open"].iloc[a] + df["close"].iloc[a]) / 2:
            return {"pattern": "Morning Star", "direction": "bullish", "strength": 3}
    return None


def _evening_star(df: pd.DataFrame) -> dict | None:
    if len(df) < 3:
        return None
    a, b, c = -3, -2, -1
    if _is_bullish(df, a) and _body(df, b) < 0.3 * _body(df, a) and not _is_bullish(df, c):
        if df["close"].iloc[c] < (df["open"].iloc[a] + df["close"].iloc[a]) / 2:
            return {"pattern": "Evening Star", "direction": "bearish", "strength": 3}
    return None


def _three_white_soldiers(df: pd.DataFrame) -> dict | None:
    if len(df) < 3:
        return None
    for i in [-3, -2, -1]:
        if not _is_bullish(df, i):
            return None
    closes = [df["close"].iloc[i] for i in [-3, -2, -1]]
    if closes[1] > closes[0] and closes[2] > closes[1]:
        return {"pattern": "Three White Soldiers", "direction": "bullish", "strength": 4}
    return None


def _three_black_crows(df: pd.DataFrame) -> dict | None:
    if len(df) < 3:
        return None
    for i in [-3, -2, -1]:
        if _is_bullish(df, i):
            return None
    closes = [df["close"].iloc[i] for i in [-3, -2, -1]]
    if closes[1] < closes[0] and closes[2] < closes[1]:
        return {"pattern": "Three Black Crows", "direction": "bearish", "strength": 4}
    return None
