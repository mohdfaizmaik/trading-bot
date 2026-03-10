"""
Backtesting Engine — Simulate trading strategies on historical data.
Tests strategy performance with P&L tracking and performance metrics.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger

from core.data_fetcher import DataFetcher
from core.risk_manager import RiskManager
from utils.helpers import format_currency


@dataclass
class BacktestTrade:
    """Record of a single backtested trade."""

    symbol: str
    direction: str
    entry_date: str
    entry_price: float
    exit_date: str
    exit_price: float
    quantity: int
    pnl: float
    pnl_pct: float


@dataclass
class BacktestResult:
    """Results of a backtesting run."""

    strategy_name: str
    start_date: str
    end_date: str
    initial_capital: float
    final_capital: float
    total_return: float
    total_return_pct: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    avg_win: float
    avg_loss: float
    max_drawdown: float
    max_drawdown_pct: float
    sharpe_ratio: float
    profit_factor: float
    trades: list = field(default_factory=list)
    equity_curve: list = field(default_factory=list)

    def print_report(self):
        """Print a formatted performance report."""
        print("\n" + "=" * 60)
        print(f"  📊 BACKTEST REPORT — {self.strategy_name}")
        print("=" * 60)
        print(f"  Period     : {self.start_date} → {self.end_date}")
        print(f"  Capital    : {format_currency(self.initial_capital)} → {format_currency(self.final_capital)}")
        print("-" * 60)
        emoji = "🟢" if self.total_return >= 0 else "🔴"
        print(f"  {emoji} Total Return   : {format_currency(self.total_return)} ({self.total_return_pct:+.2f}%)")
        print(f"  📈 Total Trades    : {self.total_trades}")
        print(f"  ✅ Winning Trades  : {self.winning_trades} ({self.win_rate:.1f}%)")
        print(f"  ❌ Losing Trades   : {self.losing_trades}")
        print(f"  📊 Avg Win         : {format_currency(self.avg_win)}")
        print(f"  📉 Avg Loss        : {format_currency(self.avg_loss)}")
        print(f"  💀 Max Drawdown    : {format_currency(self.max_drawdown)} ({self.max_drawdown_pct:.2f}%)")
        print(f"  📐 Sharpe Ratio    : {self.sharpe_ratio:.2f}")
        print(f"  ⚖️  Profit Factor   : {self.profit_factor:.2f}")
        print("=" * 60 + "\n")


class Backtester:
    """
    Backtesting engine for simulating trading strategies.

    Supports:
    - Day-by-day simulation with historical data
    - P&L tracking per trade
    - Portfolio equity curve
    - Performance metrics (Sharpe, drawdown, win rate, etc.)
    """

    def __init__(self, initial_capital: float = 100000):
        self.initial_capital = initial_capital
        self.data_fetcher = DataFetcher()

    def run(
        self,
        symbol: str,
        strategy_func,
        start_date: str = "2024-01-01",
        end_date: str = None,
        strategy_name: str = "Sentiment Strategy",
    ) -> BacktestResult:
        """
        Run a backtest on a single stock.

        Args:
            symbol: Stock symbol (e.g., 'RELIANCE')
            strategy_func: Function that takes a DataFrame row and returns 'BUY', 'SELL', or 'HOLD'
            start_date: Backtest start date 'YYYY-MM-DD'
            end_date: Backtest end date 'YYYY-MM-DD' (default: today)
            strategy_name: Name for the report

        Returns:
            BacktestResult with performance metrics
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")

        logger.info(f"🔄 Running backtest: {symbol} | {start_date} → {end_date}")

        # Fetch data
        df = self.data_fetcher.get_historical_data(
            symbol, start=start_date, end=end_date
        )

        if df.empty:
            logger.error(f"No data available for {symbol}")
            return self._empty_result(strategy_name, start_date, end_date)

        # Add technical indicators
        df = self._add_indicators(df)

        # Run simulation
        risk_manager = RiskManager(self.initial_capital)
        trades = []
        equity_curve = []
        position = None

        for i in range(len(df)):
            row = df.iloc[i]
            date_str = str(df.index[i].date()) if hasattr(df.index[i], 'date') else str(df.index[i])
            current_price = row["Close"]

            # Get signal from strategy
            signal = strategy_func(df.iloc[: i + 1])

            # Check stop-loss if position is open
            if position is not None:
                sl_price = position["stop_loss"]
                if current_price <= sl_price:
                    # Stop-loss triggered
                    pnl = (current_price - position["entry_price"]) * position["quantity"]
                    trades.append(
                        BacktestTrade(
                            symbol=symbol,
                            direction="BUY",
                            entry_date=position["entry_date"],
                            entry_price=position["entry_price"],
                            exit_date=date_str,
                            exit_price=current_price,
                            quantity=position["quantity"],
                            pnl=round(pnl, 2),
                            pnl_pct=round(
                                (pnl / (position["entry_price"] * position["quantity"])) * 100, 2
                            ),
                        )
                    )
                    risk_manager.available_capital += (
                        position["entry_price"] * position["quantity"]
                    ) + pnl
                    position = None

            # Execute signals
            if signal == "BUY" and position is None:
                quantity = risk_manager.calculate_position_size(current_price)
                if quantity > 0:
                    invested = current_price * quantity
                    risk_manager.available_capital -= invested
                    stop_loss = current_price * (1 - 0.02)  # 2% SL
                    position = {
                        "entry_price": current_price,
                        "quantity": quantity,
                        "entry_date": date_str,
                        "stop_loss": stop_loss,
                    }

            elif signal == "SELL" and position is not None:
                pnl = (current_price - position["entry_price"]) * position["quantity"]
                trades.append(
                    BacktestTrade(
                        symbol=symbol,
                        direction="BUY",
                        entry_date=position["entry_date"],
                        entry_price=position["entry_price"],
                        exit_date=date_str,
                        exit_price=current_price,
                        quantity=position["quantity"],
                        pnl=round(pnl, 2),
                        pnl_pct=round(
                            (pnl / (position["entry_price"] * position["quantity"])) * 100, 2
                        ),
                    )
                )
                risk_manager.available_capital += (
                    position["entry_price"] * position["quantity"]
                ) + pnl
                position = None

            # Track equity
            portfolio_value = risk_manager.available_capital
            if position:
                portfolio_value += current_price * position["quantity"]
            equity_curve.append({"date": date_str, "value": round(portfolio_value, 2)})

        # Close any open position at end
        if position is not None:
            final_price = df.iloc[-1]["Close"]
            pnl = (final_price - position["entry_price"]) * position["quantity"]
            trades.append(
                BacktestTrade(
                    symbol=symbol,
                    direction="BUY",
                    entry_date=position["entry_date"],
                    entry_price=position["entry_price"],
                    exit_date=str(df.index[-1].date()) if hasattr(df.index[-1], 'date') else str(df.index[-1]),
                    exit_price=final_price,
                    quantity=position["quantity"],
                    pnl=round(pnl, 2),
                    pnl_pct=round(
                        (pnl / (position["entry_price"] * position["quantity"])) * 100, 2
                    ),
                )
            )

        # Calculate metrics
        result = self._calculate_metrics(
            trades, equity_curve, strategy_name, start_date, end_date
        )

        result.print_report()
        return result

    def run_sentiment_backtest(
        self,
        symbol: str,
        start_date: str = "2024-01-01",
        end_date: str = None,
        rsi_buy_threshold: float = 40,
        rsi_sell_threshold: float = 70,
    ) -> BacktestResult:
        """
        Run a backtest using RSI-based strategy (simulating sentiment).
        For true sentiment backtesting, historical sentiment data would be needed.
        """

        def rsi_strategy(df_slice: pd.DataFrame) -> str:
            """Simple RSI strategy as sentiment proxy."""
            if len(df_slice) < 15:
                return "HOLD"

            import ta as ta_lib

            rsi = ta_lib.momentum.RSIIndicator(
                close=df_slice["Close"], window=14
            ).rsi()

            latest_rsi = rsi.iloc[-1]
            if pd.isna(latest_rsi):
                return "HOLD"

            if latest_rsi < rsi_buy_threshold:
                return "BUY"
            elif latest_rsi > rsi_sell_threshold:
                return "SELL"
            return "HOLD"

        return self.run(
            symbol=symbol,
            strategy_func=rsi_strategy,
            start_date=start_date,
            end_date=end_date,
            strategy_name=f"RSI Strategy (Buy<{rsi_buy_threshold}, Sell>{rsi_sell_threshold})",
        )

    def _add_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add technical indicators to the DataFrame."""
        if len(df) >= 14:
            df["RSI"] = ta.momentum.RSIIndicator(close=df["Close"], window=14).rsi()
        if len(df) >= 26:
            macd = ta.trend.MACD(close=df["Close"])
            df["MACD"] = macd.macd()
            df["MACD_Signal"] = macd.macd_signal()
        if len(df) >= 20:
            bb = ta.volatility.BollingerBands(close=df["Close"])
            df["BB_Upper"] = bb.bollinger_hband()
            df["BB_Lower"] = bb.bollinger_lband()
        return df

    def _calculate_metrics(
        self,
        trades: list,
        equity_curve: list,
        strategy_name: str,
        start_date: str,
        end_date: str,
    ) -> BacktestResult:
        """Calculate performance metrics from trades."""

        if not trades:
            return self._empty_result(strategy_name, start_date, end_date)

        wins = [t for t in trades if t.pnl > 0]
        losses = [t for t in trades if t.pnl <= 0]

        total_pnl = sum(t.pnl for t in trades)
        final_capital = self.initial_capital + total_pnl

        # Win rate
        win_rate = (len(wins) / len(trades)) * 100 if trades else 0

        # Average win/loss
        avg_win = sum(t.pnl for t in wins) / len(wins) if wins else 0
        avg_loss = sum(t.pnl for t in losses) / len(losses) if losses else 0

        # Profit factor
        gross_profit = sum(t.pnl for t in wins) if wins else 0
        gross_loss = abs(sum(t.pnl for t in losses)) if losses else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0

        # Max drawdown
        equity_values = [e["value"] for e in equity_curve]
        max_drawdown, max_drawdown_pct = self._max_drawdown(equity_values)

        # Sharpe ratio (annualized)
        if len(equity_values) > 1:
            returns = pd.Series(equity_values).pct_change().dropna()
            if returns.std() > 0:
                sharpe = (returns.mean() / returns.std()) * np.sqrt(252)
            else:
                sharpe = 0.0
        else:
            sharpe = 0.0

        return BacktestResult(
            strategy_name=strategy_name,
            start_date=start_date,
            end_date=end_date,
            initial_capital=self.initial_capital,
            final_capital=round(final_capital, 2),
            total_return=round(total_pnl, 2),
            total_return_pct=round((total_pnl / self.initial_capital) * 100, 2),
            total_trades=len(trades),
            winning_trades=len(wins),
            losing_trades=len(losses),
            win_rate=round(win_rate, 2),
            avg_win=round(avg_win, 2),
            avg_loss=round(avg_loss, 2),
            max_drawdown=round(max_drawdown, 2),
            max_drawdown_pct=round(max_drawdown_pct, 2),
            sharpe_ratio=round(sharpe, 2),
            profit_factor=round(profit_factor, 2),
            trades=trades,
            equity_curve=equity_curve,
        )

    def _max_drawdown(self, equity_values: list) -> tuple:
        """Calculate maximum drawdown from equity curve."""
        if not equity_values:
            return 0.0, 0.0

        peak = equity_values[0]
        max_dd = 0.0
        max_dd_pct = 0.0

        for value in equity_values:
            if value > peak:
                peak = value
            drawdown = peak - value
            dd_pct = (drawdown / peak) * 100 if peak > 0 else 0

            if drawdown > max_dd:
                max_dd = drawdown
                max_dd_pct = dd_pct

        return max_dd, max_dd_pct

    def _empty_result(self, name, start, end):
        return BacktestResult(
            strategy_name=name,
            start_date=start,
            end_date=end,
            initial_capital=self.initial_capital,
            final_capital=self.initial_capital,
            total_return=0,
            total_return_pct=0,
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            win_rate=0,
            avg_win=0,
            avg_loss=0,
            max_drawdown=0,
            max_drawdown_pct=0,
            sharpe_ratio=0,
            profit_factor=0,
        )

    def plot_equity_curve(self, result: BacktestResult, save_path: str = None):
        """Plot the equity curve from backtest results."""
        try:
            import matplotlib.pyplot as plt

            dates = [e["date"] for e in result.equity_curve]
            values = [e["value"] for e in result.equity_curve]

            fig, ax = plt.subplots(figsize=(14, 6))

            ax.plot(range(len(values)), values, linewidth=1.5, color="#2196F3")
            ax.fill_between(
                range(len(values)),
                values,
                result.initial_capital,
                alpha=0.1,
                color="#2196F3",
            )

            # Starting capital line
            ax.axhline(
                y=result.initial_capital,
                color="gray",
                linestyle="--",
                alpha=0.5,
                label=f"Initial Capital: {format_currency(result.initial_capital)}",
            )

            ax.set_title(
                f"Equity Curve — {result.strategy_name}\n"
                f"Return: {result.total_return_pct:+.2f}% | "
                f"Sharpe: {result.sharpe_ratio:.2f} | "
                f"Max DD: {result.max_drawdown_pct:.1f}%",
                fontsize=13,
            )
            ax.set_ylabel("Portfolio Value (₹)")
            ax.set_xlabel("Trading Days")
            ax.legend()
            ax.grid(True, alpha=0.3)

            plt.tight_layout()

            if save_path:
                plt.savefig(save_path, dpi=150, bbox_inches="tight")
                logger.info(f"Equity curve saved to {save_path}")
            else:
                plt.show()

        except ImportError:
            logger.warning("matplotlib not installed. Cannot plot equity curve.")
