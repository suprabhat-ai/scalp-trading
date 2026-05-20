"""
Entry point.

  python main.py             → starts in simulate mode (switches to live via UI toggle)
  python main.py --live      → starts in live mode (Kite WebSocket)
"""
import argparse
import threading
import uvicorn
import logging
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

from config import settings
from data.candle_aggregator import CandleAggregator
from data.candle_store import CandleStore
from signals.engine import SignalEngine
from signals import api as signal_api
from dashboard.console import ConsoleDashboard


def _has_live_credentials() -> bool:
    return bool(settings.api_key and settings.access_token)


def _make_sim_feed(aggregator):
    from data.simulator import TickSimulator
    symbols = [s.split(":")[-1] for s in settings.watchlist]
    return TickSimulator(aggregator, symbols, on_price=signal_api.track_price)


def _make_live_feed(aggregator):
    from data.feed import KiteFeed
    from kiteconnect import KiteConnect
    kite = KiteConnect(api_key=settings.api_key)
    kite.set_access_token(settings.access_token)
    instruments = kite.instruments("NSE")
    symbol_set = {s.split(":")[-1] for s in settings.watchlist}
    token_map = {
        inst["instrument_token"]: inst["tradingsymbol"]
        for inst in instruments
        if inst["tradingsymbol"] in symbol_set
    }
    return KiteFeed(aggregator, token_map, on_price=signal_api.track_price)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Start in live Kite mode")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    store      = CandleStore()
    dashboard  = ConsoleDashboard()

    def on_signal(sig):
        signal_api.record(sig)
        dashboard.add_signal(sig)
        log.info(str(sig))

    engine     = SignalEngine(store, on_signal=on_signal)
    aggregator = CandleAggregator(
        timeframes=settings.timeframes,
        on_candle_closed=engine.on_candle,
    )

    live_available = _has_live_credentials()
    current_feed   = [None]          # list so the closure can rebind
    feed_lock      = threading.Lock()

    def switch_feed(mode: str):
        with feed_lock:
            old = current_feed[0]
            if old is not None:
                old.stop()
                log.info("Stopped previous feed")

            # Reset pipeline state so old candles don't pollute the new feed
            aggregator.reset()
            store.clear()
            signal_api._prices.clear()

            if mode == "live":
                feed = _make_live_feed(aggregator)
                log.info("Switched to live Kite feed")
            else:
                feed = _make_sim_feed(aggregator)
                log.info("Switched to simulate feed")

            current_feed[0] = feed
            feed.start()

    signal_api.configure_mode(live_available, switch_feed)

    # Start in the requested mode
    start_mode = "live" if (args.live and live_available) else "simulate"
    signal_api.set_mode(start_mode)
    switch_feed(start_mode)

    api_thread = threading.Thread(
        target=uvicorn.run,
        kwargs={"app": signal_api.app, "host": "0.0.0.0", "port": args.port, "log_level": "warning"},
        daemon=True,
    )
    api_thread.start()
    log.info("Dashboard → http://0.0.0.0:%d  (mode: %s)", args.port, start_mode)

    dashboard.start()

    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log.info("Shutting down...")
        if current_feed[0]:
            current_feed[0].stop()
        dashboard.stop()


if __name__ == "__main__":
    main()
