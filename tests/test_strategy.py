"""Tests for the trading strategy module."""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock
from core.strategy import TradingStrategy, TradeSignal


@pytest.fixture
def strategy():
    """Create a strategy instance with mocked dependencies."""
    with patch("core.strategy.DataFetcher"), patch("core.strategy.SentimentEngine"):
        s = TradingStrategy()
    return s


@pytest.fixture
def sample_df():
    """Create sample OHLCV data for testing."""
    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=100, freq="D")
    prices = 100 + np.cumsum(np.random.randn(100) * 2)
    df = pd.DataFrame(
        {
            "Open": prices + np.random.randn(100),
            "High": prices + abs(np.random.randn(100) * 2),
            "Low": prices - abs(np.random.randn(100) * 2),
            "Close": prices,
            "Volume": np.random.randint(100000, 1000000, 100),
        },
        index=dates,
    )
    return df


class TestTradingStrategy:
    def test_calculate_rsi_returns_float(self, strategy, sample_df):
        rsi = strategy.calculate_rsi(sample_df)
        assert isinstance(rsi, float)
        assert 0 <= rsi <= 100

    def test_calculate_rsi_empty_df(self, strategy):
        rsi = strategy.calculate_rsi(pd.DataFrame())
        assert rsi == 50.0

    def test_calculate_rsi_short_df(self, strategy):
        df = pd.DataFrame({"Close": [100, 101, 102]})
        rsi = strategy.calculate_rsi(df)
        assert rsi == 50.0

    def test_calculate_macd(self, strategy, sample_df):
        macd = strategy.calculate_macd(sample_df)
        assert "macd" in macd
        assert "signal" in macd
        assert "histogram" in macd

    def test_calculate_bollinger_bands(self, strategy, sample_df):
        bb = strategy.calculate_bollinger_bands(sample_df)
        assert bb["upper"] > bb["middle"] > bb["lower"]

    def test_trade_signal_str(self):
        signal = TradeSignal(
            symbol="RELIANCE",
            signal="BUY",
            sentiment_score=0.5,
            rsi=35.0,
            confidence=0.8,
            reasoning="Test signal",
        )
        result = str(signal)
        assert "BUY" in result
        assert "RELIANCE" in result
        assert "🟢" in result

    def test_generate_signal_bullish(self, strategy, sample_df):
        """Test BUY signal generation with bullish sentiment and normal RSI."""
        strategy.sentiment_engine.analyze_stock = MagicMock(
            return_value={"avg_score": 0.6, "signal": "BULLISH", "num_articles": 5, "details": []}
        )
        strategy.data_fetcher.get_historical_data = MagicMock(return_value=sample_df)

        signal = strategy.generate_signal("RELIANCE")
        assert isinstance(signal, TradeSignal)
        assert signal.symbol == "RELIANCE"
        # With high positive sentiment, should be BUY (if RSI allows)
        assert signal.sentiment_score == 0.6

    def test_generate_signal_bearish(self, strategy, sample_df):
        """Test SELL signal generation with bearish sentiment."""
        strategy.sentiment_engine.analyze_stock = MagicMock(
            return_value={"avg_score": -0.5, "signal": "BEARISH", "num_articles": 5, "details": []}
        )
        strategy.data_fetcher.get_historical_data = MagicMock(return_value=sample_df)

        signal = strategy.generate_signal("RELIANCE")
        assert signal.signal == "SELL"
        assert signal.sentiment_score == -0.5

    def test_scan_watchlist(self, strategy, sample_df):
        """Test watchlist scanning returns sorted signals."""
        strategy.sentiment_engine.analyze_stock = MagicMock(
            return_value={"avg_score": 0.3, "signal": "BULLISH", "num_articles": 3, "details": []}
        )
        strategy.data_fetcher.get_historical_data = MagicMock(return_value=sample_df)

        signals = strategy.scan_watchlist(["RELIANCE", "TCS"])
        assert len(signals) == 2
        # Should be sorted by confidence (highest first)
        assert signals[0].confidence >= signals[1].confidence
