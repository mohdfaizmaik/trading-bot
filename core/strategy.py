"""
Trading Strategy — Sentiment + Technical hybrid.
Combines LLM sentiment scores with RSI for trade signal generation.
"""

import pandas as pd
import ta
from dataclasses import dataclass
from loguru import logger

from core.data_fetcher import DataFetcher
from core.sentiment_engine import SentimentEngine


@dataclass
class TradeSignal:
    """Represents a generated trade signal."""

    symbol: str
    signal: str  # "BUY", "SELL", "HOLD"
    sentiment_score: float
    rsi: float
    confidence: float  # 0.0 to 1.0
    reasoning: str

    def __str__(self):
        emoji = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🟡"}
        return (
            f"{emoji.get(self.signal, '⚪')} {self.signal} {self.symbol} | "
            f"Sentiment: {self.sentiment_score:+.2f} | RSI: {self.rsi:.1f} | "
            f"Confidence: {self.confidence:.0%} | {self.reasoning}"
        )


class TradingStrategy:
    """
    Sentiment + Technical Analysis hybrid strategy.

    Buy when:
        - Sentiment is bullish (>0.2) AND RSI is not overbought (<70)
    Sell when:
        - Sentiment is bearish (<-0.2) OR RSI is overbought (>75)
    Hold otherwise.
    """

    def __init__(
        self,
        sentiment_threshold_buy: float = 0.2,
        sentiment_threshold_sell: float = -0.2,
        rsi_overbought: float = 70.0,
        rsi_oversold: float = 30.0,
        rsi_period: int = 14,
    ):
        self.data_fetcher = DataFetcher()
        self.sentiment_engine = SentimentEngine()

        # Strategy parameters
        self.sentiment_threshold_buy = sentiment_threshold_buy
        self.sentiment_threshold_sell = sentiment_threshold_sell
        self.rsi_overbought = rsi_overbought
        self.rsi_oversold = rsi_oversold
        self.rsi_period = rsi_period

    def calculate_rsi(self, df: pd.DataFrame) -> float:
        """Calculate the latest RSI value from OHLCV data."""
        if df.empty or len(df) < self.rsi_period + 1:
            return 50.0  # Default neutral RSI

        rsi_series = ta.momentum.RSIIndicator(
            close=df["Close"], window=self.rsi_period
        ).rsi()

        latest_rsi = rsi_series.iloc[-1]
        return round(latest_rsi, 2) if pd.notna(latest_rsi) else 50.0

    def calculate_macd(self, df: pd.DataFrame) -> dict:
        """Calculate MACD indicator."""
        if df.empty or len(df) < 26:
            return {"macd": 0, "signal": 0, "histogram": 0}

        macd_indicator = ta.trend.MACD(close=df["Close"])

        return {
            "macd": round(macd_indicator.macd().iloc[-1], 4),
            "signal": round(macd_indicator.macd_signal().iloc[-1], 4),
            "histogram": round(macd_indicator.macd_diff().iloc[-1], 4),
        }

    def calculate_bollinger_bands(self, df: pd.DataFrame) -> dict:
        """Calculate Bollinger Bands."""
        if df.empty or len(df) < 20:
            return {"upper": 0, "middle": 0, "lower": 0, "pband": 0.5}

        bb = ta.volatility.BollingerBands(close=df["Close"])

        return {
            "upper": round(bb.bollinger_hband().iloc[-1], 2),
            "middle": round(bb.bollinger_mavg().iloc[-1], 2),
            "lower": round(bb.bollinger_lband().iloc[-1], 2),
            "pband": round(bb.bollinger_pband().iloc[-1], 4),
        }

    def generate_signal(self, symbol: str) -> TradeSignal:
        """
        Generate a trade signal for a single stock.

        Combines sentiment analysis + RSI for decision making.
        """
        # Get sentiment
        sentiment_result = self.sentiment_engine.analyze_stock(symbol)
        sentiment_score = sentiment_result["avg_score"]

        # Get price data & RSI
        df = self.data_fetcher.get_historical_data(symbol, period="3mo")
        rsi = self.calculate_rsi(df)
        macd = self.calculate_macd(df)

        # Decision logic
        signal = "HOLD"
        confidence = 0.0
        reasoning = ""

        # ── BUY conditions ──
        if sentiment_score >= self.sentiment_threshold_buy and rsi < self.rsi_overbought:
            signal = "BUY"
            # Higher confidence when sentiment is strong AND RSI is oversold
            if rsi < self.rsi_oversold:
                confidence = min(1.0, abs(sentiment_score) + 0.3)
                reasoning = "Strong bullish sentiment + RSI oversold — high conviction buy"
            else:
                confidence = min(1.0, abs(sentiment_score))
                reasoning = "Bullish sentiment + RSI acceptable"

            # MACD confirmation
            if macd["histogram"] > 0:
                confidence = min(1.0, confidence + 0.1)
                reasoning += " + MACD bullish crossover"

        # ── SELL conditions ──
        elif sentiment_score <= self.sentiment_threshold_sell:
            signal = "SELL"
            confidence = min(1.0, abs(sentiment_score))
            reasoning = "Bearish sentiment detected"

            if rsi > self.rsi_overbought:
                confidence = min(1.0, confidence + 0.2)
                reasoning += " + RSI overbought"

        elif rsi > self.rsi_overbought + 5:  # Very overbought
            signal = "SELL"
            confidence = 0.5
            reasoning = "RSI extremely overbought — potential reversal"

        # ── HOLD ──
        else:
            signal = "HOLD"
            confidence = 0.3
            reasoning = (
                f"Sentiment neutral ({sentiment_score:+.2f}) "
                f"and RSI normal ({rsi:.0f})"
            )

        trade_signal = TradeSignal(
            symbol=symbol,
            signal=signal,
            sentiment_score=sentiment_score,
            rsi=rsi,
            confidence=round(confidence, 2),
            reasoning=reasoning,
        )

        logger.info(str(trade_signal))
        return trade_signal

    def scan_watchlist(self, symbols: list) -> list[TradeSignal]:
        """Generate signals for all watchlist stocks."""
        logger.info(f"🔍 Scanning {len(symbols)} stocks for signals...")
        signals = []

        for symbol in symbols:
            try:
                signal = self.generate_signal(symbol)
                signals.append(signal)
            except Exception as e:
                logger.error(f"Error scanning {symbol}: {e}")

        # Sort by confidence (highest first)
        signals.sort(key=lambda s: s.confidence, reverse=True)

        # Summary
        buy_signals = [s for s in signals if s.signal == "BUY"]
        sell_signals = [s for s in signals if s.signal == "SELL"]
        logger.info(
            f"📊 Scan complete: {len(buy_signals)} BUY, "
            f"{len(sell_signals)} SELL, "
            f"{len(signals) - len(buy_signals) - len(sell_signals)} HOLD"
        )

        return signals
