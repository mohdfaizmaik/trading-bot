"""
Data Fetcher — Fetch historical & live market data.
Primary: yfinance (free, no broker needed)
Secondary: Angel One SmartAPI (live data)
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
from pathlib import Path

from config.settings import DATA_DIR
from utils.helpers import nse_symbol
from loguru import logger


class DataFetcher:
    """Fetches and caches market data for NSE/BSE stocks."""

    def __init__(self, cache_dir=None):
        self.cache_dir = cache_dir or DATA_DIR
        self.cache_dir.mkdir(exist_ok=True)

    def get_historical_data(
        self,
        symbol: str,
        period: str = "1y",
        interval: str = "1d",
        start: str = None,
        end: str = None,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """
        Fetch historical OHLCV data for an NSE stock.

        Args:
            symbol: Stock symbol (e.g., 'RELIANCE')
            period: Data period ('1mo', '3mo', '6mo', '1y', '2y', '5y')
            interval: Candle interval ('1m', '5m', '15m', '1h', '1d', '1wk')
            start: Start date string 'YYYY-MM-DD' (overrides period)
            end: End date string 'YYYY-MM-DD'
            use_cache: Whether to use cached data

        Returns:
            DataFrame with columns: Open, High, Low, Close, Volume
        """
        cache_key = f"{symbol}_{interval}_{period}"
        cache_file = self.cache_dir / f"{cache_key}.csv"

        # Try cached data first
        if use_cache and cache_file.exists():
            cached_df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
            cache_age = datetime.now() - datetime.fromtimestamp(cache_file.stat().st_mtime)
            if cache_age < timedelta(hours=12):
                logger.info(f"Using cached data for {symbol} ({len(cached_df)} rows)")
                return cached_df

        # Fetch from yfinance
        try:
            ticker = yf.Ticker(nse_symbol(symbol))

            if start and end:
                df = ticker.history(start=start, end=end, interval=interval)
            else:
                df = ticker.history(period=period, interval=interval)

            if df.empty:
                logger.warning(f"No data returned for {symbol}")
                return pd.DataFrame()

            # Clean up columns
            df = df[["Open", "High", "Low", "Close", "Volume"]]
            df.index.name = "Date"

            # Cache the data
            df.to_csv(cache_file)
            logger.info(f"Fetched {len(df)} rows for {symbol} from yfinance")

            return df

        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {e}")

            # Fallback to cache even if stale
            if cache_file.exists():
                logger.warning(f"Using stale cache for {symbol}")
                return pd.read_csv(cache_file, index_col=0, parse_dates=True)

            return pd.DataFrame()

    def get_live_price(self, symbol: str) -> dict:
        """
        Get the latest price info for a stock.

        Returns:
            dict with keys: price, change, change_pct, volume, high, low
        """
        try:
            ticker = yf.Ticker(nse_symbol(symbol))
            info = ticker.fast_info

            return {
                "symbol": symbol,
                "price": round(info.last_price, 2),
                "previous_close": round(info.previous_close, 2),
                "change": round(info.last_price - info.previous_close, 2),
                "change_pct": round(
                    ((info.last_price - info.previous_close) / info.previous_close) * 100, 2
                ),
                "day_high": round(info.day_high, 2) if info.day_high else None,
                "day_low": round(info.day_low, 2) if info.day_low else None,
                "volume": info.last_volume,
            }
        except Exception as e:
            logger.error(f"Error fetching live price for {symbol}: {e}")
            return {"symbol": symbol, "price": 0, "error": str(e)}

    def get_multiple_stocks_data(
        self, symbols: list, period: str = "1y", interval: str = "1d"
    ) -> dict:
        """Fetch historical data for multiple stocks."""
        data = {}
        for symbol in symbols:
            df = self.get_historical_data(symbol, period=period, interval=interval)
            if not df.empty:
                data[symbol] = df
        return data

    def get_live_prices(self, symbols: list) -> list:
        """Get live prices for multiple stocks."""
        prices = []
        for symbol in symbols:
            price_info = self.get_live_price(symbol)
            prices.append(price_info)
        return prices

    def clear_cache(self, symbol: str = None):
        """Clear cached data files."""
        if symbol:
            for f in self.cache_dir.glob(f"{symbol}_*.csv"):
                f.unlink()
                logger.info(f"Cleared cache: {f.name}")
        else:
            for f in self.cache_dir.glob("*.csv"):
                f.unlink()
            logger.info("Cleared all cached data")
