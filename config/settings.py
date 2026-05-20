from pydantic import BaseModel
from dotenv import load_dotenv
import os

load_dotenv()


class Settings(BaseModel):
    api_key: str = os.getenv("KITE_API_KEY", "")
    api_secret: str = os.getenv("KITE_API_SECRET", "")
    access_token: str = os.getenv("KITE_ACCESS_TOKEN", "")

    # Candle timeframes in seconds
    timeframes: list[int] = [60, 300]  # 1m, 5m

    # Instruments to watch (NSE tokens)
    watchlist: list[str] = ["NSE:NIFTY50", "NSE:BANKNIFTY"]

    # Signal thresholds
    rsi_oversold: float = 30.0
    rsi_overbought: float = 70.0
    vwap_deviation_pct: float = 0.5   # % away from VWAP to trigger
    volume_spike_multiplier: float = 2.0  # x avg volume

    # EMA periods
    ema_fast: int = 9
    ema_slow: int = 21


settings = Settings()
