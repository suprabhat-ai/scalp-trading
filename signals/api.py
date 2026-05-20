"""
FastAPI — signals, prices, stats endpoints + serves the dashboard UI.
"""
import os
import threading
from collections import deque
from dataclasses import asdict

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from signals.engine import Signal

MAX_HISTORY = 500
_history: deque[Signal] = deque(maxlen=MAX_HISTORY)
_prices: dict = {}
_prices_lock = threading.Lock()

# ── mode management ───────────────────────────────────────────────────────────
_mode = "simulate"
_live_available = False
_switch_fn = None   # set by main.py: callable(mode: str) -> None


def configure_mode(live_available: bool, switch_fn):
    global _live_available, _switch_fn
    _live_available = live_available
    _switch_fn = switch_fn

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_STATIC = os.path.join(_ROOT, "dashboard", "static")

app = FastAPI(title="ScalpSignal Pro")


# ── public helpers (called from other modules) ───────────────────────────────

def record(signal: Signal):
    _history.append(signal)


def set_mode(mode: str):
    global _mode
    _mode = mode


def track_price(symbol: str, price: float):
    with _prices_lock:
        entry = _prices.get(symbol)
        open_price = entry["open"] if entry else price
        change_pct = round(((price - open_price) / open_price) * 100, 3) if open_price else 0
        _prices[symbol] = {
            "price": round(price, 2),
            "open": round(open_price, 2),
            "change_pct": change_pct,
        }


# ── API routes (must be defined before static mount) ─────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "signals_recorded": len(_history)}


@app.get("/signals")
def get_signals(limit: int = 200):
    return JSONResponse([_serialize(s) for s in list(_history)[-limit:]])


@app.get("/signals/{symbol}")
def get_signals_for_symbol(symbol: str, limit: int = 200):
    filtered = [s for s in _history if s.symbol.upper() == symbol.upper()]
    return JSONResponse([_serialize(s) for s in filtered[-limit:]])


@app.get("/prices")
def get_prices():
    with _prices_lock:
        return JSONResponse(dict(_prices))


@app.get("/mode")
def get_mode():
    return {"mode": _mode, "live_available": _live_available}


class _ModeReq(BaseModel):
    mode: str


@app.post("/mode")
def post_mode(req: _ModeReq):
    global _mode
    if req.mode not in ("simulate", "live"):
        raise HTTPException(400, "mode must be 'simulate' or 'live'")
    if req.mode == "live" and not _live_available:
        raise HTTPException(400, "Live mode unavailable: no Kite credentials configured")
    if req.mode == _mode:
        return {"mode": _mode}
    if _switch_fn:
        _switch_fn(req.mode)
    _mode = req.mode
    return {"mode": _mode}


@app.get("/stats")
def get_stats():
    signals = list(_history)
    buy = sum(1 for s in signals if s.direction == "BUY")
    sell = sum(1 for s in signals if s.direction == "SELL")
    strong = sum(1 for s in signals if abs(s.score) >= 6)
    return JSONResponse({"total": len(signals), "buy": buy, "sell": sell, "strong": strong})


# ── serve UI ──────────────────────────────────────────────────────────────────

@app.get("/")
async def ui():
    return FileResponse(os.path.join(_STATIC, "index.html"))


app.mount("/static", StaticFiles(directory=_STATIC), name="static")


# ── internal ─────────────────────────────────────────────────────────────────

def _serialize(s: Signal) -> dict:
    d = asdict(s)
    d["timestamp"] = s.timestamp.isoformat()
    return d
