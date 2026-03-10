"""Tests for the backtesting engine."""

import pytest
import pandas as pd
import numpy as np
from core.backtester import Backtester, BacktestResult
from unittest.mock import patch, MagicMock


@pytest.fixture
def backtester():
    return Backtester(initial_capital=100000)


@pytest.fixture
def sample_data():
    """Generate sample OHLCV data with a clear trend."""
    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=200, freq="D")
    # Uptrend then downtrend
    prices_up = 100 + np.arange(100) * 0.5 + np.random.randn(100) * 2
    prices_down = prices_up[-1] - np.arange(100) * 0.5 + np.random.randn(100) * 2
    prices = np.concatenate([prices_up, prices_down])

    return pd.DataFrame(
        {
            "Open": prices + np.random.randn(200),
            "High": prices + abs(np.random.randn(200) * 2),
            "Low": prices - abs(np.random.randn(200) * 2),
            "Close": prices,
            "Volume": np.random.randint(100000, 1000000, 200),
        },
        index=dates,
    )


class TestBacktester:
    def test_run_with_simple_strategy(self, backtester, sample_data):
        """Test backtest with a basic buy-and-hold strategy."""
        call_count = [0]

        def buy_once(df_slice):
            call_count[0] += 1
            if call_count[0] == 20:  # Buy on day 20
                return "BUY"
            elif call_count[0] == 100:  # Sell on day 100
                return "SELL"
            return "HOLD"

        with patch.object(backtester.data_fetcher, "get_historical_data", return_value=sample_data):
            result = backtester.run(
                symbol="TEST",
                strategy_func=buy_once,
                start_date="2024-01-01",
                end_date="2024-07-18",
            )

        assert isinstance(result, BacktestResult)
        assert result.initial_capital == 100000
        assert result.total_trades >= 1

    def test_empty_data(self, backtester):
        """Test backtest with no data."""
        with patch.object(backtester.data_fetcher, "get_historical_data", return_value=pd.DataFrame()):
            result = backtester.run(
                symbol="TEST",
                strategy_func=lambda x: "HOLD",
                start_date="2024-01-01",
            )
        assert result.total_trades == 0
        assert result.final_capital == 100000

    def test_max_drawdown_calculation(self, backtester):
        equity = [100, 110, 105, 95, 100, 90, 85, 100]
        max_dd, max_dd_pct = backtester._max_drawdown(equity)
        # Peak was 110, lowest after was 85 = 25 drawdown
        assert max_dd == 25
        assert round(max_dd_pct, 2) == round((25 / 110) * 100, 2)

    def test_max_drawdown_no_drawdown(self, backtester):
        equity = [100, 101, 102, 103, 104]
        max_dd, max_dd_pct = backtester._max_drawdown(equity)
        assert max_dd == 0

    def test_result_print_report(self):
        """Test that print_report doesn't crash."""
        result = BacktestResult(
            strategy_name="Test",
            start_date="2024-01-01",
            end_date="2024-12-31",
            initial_capital=100000,
            final_capital=110000,
            total_return=10000,
            total_return_pct=10.0,
            total_trades=20,
            winning_trades=12,
            losing_trades=8,
            win_rate=60.0,
            avg_win=1500,
            avg_loss=-750,
            max_drawdown=5000,
            max_drawdown_pct=5.0,
            sharpe_ratio=1.5,
            profit_factor=2.0,
        )
        result.print_report()  # Should not raise
