"""
Zerodha Kite WebSocket feed — connects, subscribes to instruments,
and forwards ticks to the CandleAggregator.
"""
import logging
from kiteconnect import KiteTicker
from config import settings
from data.candle_aggregator import CandleAggregator

log = logging.getLogger(__name__)


class KiteFeed:
    def __init__(self, aggregator: CandleAggregator, token_symbol_map: dict[int, str], on_price=None):
        self._agg = aggregator
        self._token_symbol_map = token_symbol_map  # {instrument_token: symbol}
        self._on_price = on_price
        self._kws = KiteTicker(settings.api_key, settings.access_token)
        self._setup_handlers()

    def _setup_handlers(self):
        self._kws.on_connect = self._on_connect
        self._kws.on_ticks = self._on_ticks
        self._kws.on_close = self._on_close
        self._kws.on_error = self._on_error

    def _on_connect(self, ws, response):
        tokens = list(self._token_symbol_map.keys())
        ws.subscribe(tokens)
        ws.set_mode(ws.MODE_FULL, tokens)
        log.info("Subscribed to %d instruments", len(tokens))

    def _on_ticks(self, ws, ticks):
        for tick in ticks:
            token = tick["instrument_token"]
            symbol = self._token_symbol_map.get(token)
            if not symbol:
                continue
            ltp = tick.get("last_price", 0)
            volume = tick.get("volume_traded", 0)
            ts = int(tick["exchange_timestamp"].timestamp()) if tick.get("exchange_timestamp") else None
            self._agg.on_tick(symbol, ltp, volume, ts)
            if self._on_price:
                self._on_price(symbol, ltp)

    def _on_close(self, ws, code, reason):
        log.warning("WebSocket closed: %s %s", code, reason)

    def _on_error(self, ws, code, reason):
        log.error("WebSocket error: %s %s", code, reason)

    def start(self):
        log.info("Starting Kite WebSocket feed...")
        self._kws.connect(threaded=True)

    def stop(self):
        self._kws.stop()
