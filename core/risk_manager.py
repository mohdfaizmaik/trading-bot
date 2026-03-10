"""
Risk Manager — Position sizing, stop-loss, and capital management.
Enforces trading discipline and prevents catastrophic losses.
"""

from dataclasses import dataclass, field
from datetime import date
from loguru import logger

from config.settings import (
    INITIAL_CAPITAL,
    MAX_CAPITAL_PER_TRADE_PCT,
    STOP_LOSS_PCT,
    MAX_DAILY_LOSS_PCT,
    MAX_OPEN_POSITIONS,
)


@dataclass
class Position:
    """Represents an open trading position."""

    symbol: str
    entry_price: float
    quantity: int
    direction: str  # "BUY" or "SELL"
    stop_loss: float = 0.0
    target_price: float = 0.0
    entry_time: str = ""
    pnl: float = 0.0

    @property
    def invested_value(self):
        return self.entry_price * self.quantity


class RiskManager:
    """
    Manages risk parameters for the trading bot.
    - Position sizing based on available capital
    - Automatic stop-loss calculation
    - Daily loss limit enforcement
    - Maximum concurrent positions
    """

    def __init__(self, initial_capital: float = None):
        self.initial_capital = initial_capital or INITIAL_CAPITAL
        self.available_capital = self.initial_capital
        self.open_positions: list[Position] = []
        self.closed_positions: list[Position] = []
        self.daily_pnl: float = 0.0
        self.total_pnl: float = 0.0
        self._current_date: date = date.today()

    def can_trade(self) -> tuple[bool, str]:
        """
        Check if a new trade is allowed based on risk rules.

        Returns:
            (can_trade: bool, reason: str)
        """
        # Reset daily P&L if new day
        today = date.today()
        if today != self._current_date:
            self._current_date = today
            self.daily_pnl = 0.0

        # Check daily loss limit
        daily_loss_limit = self.initial_capital * (MAX_DAILY_LOSS_PCT / 100)
        if abs(self.daily_pnl) >= daily_loss_limit and self.daily_pnl < 0:
            msg = (
                f"Daily loss limit reached: ₹{abs(self.daily_pnl):.2f} "
                f"(limit: ₹{daily_loss_limit:.2f})"
            )
            logger.warning(f"🛑 {msg}")
            return False, msg

        # Check max open positions
        if len(self.open_positions) >= MAX_OPEN_POSITIONS:
            msg = f"Max open positions reached: {len(self.open_positions)}/{MAX_OPEN_POSITIONS}"
            logger.warning(f"🛑 {msg}")
            return False, msg

        # Check if capital is available
        if self.available_capital <= 0:
            msg = "No available capital for new trades"
            logger.warning(f"🛑 {msg}")
            return False, msg

        return True, "Trade allowed"

    def calculate_position_size(self, price: float) -> int:
        """
        Calculate the number of shares to buy based on risk rules.

        Args:
            price: Current stock price

        Returns:
            Number of shares to buy (0 if trade not allowed)
        """
        can, reason = self.can_trade()
        if not can:
            return 0

        # Max capital per trade
        max_trade_value = self.available_capital * (MAX_CAPITAL_PER_TRADE_PCT / 100)
        max_trade_value = min(max_trade_value, self.available_capital)

        # Calculate quantity
        quantity = int(max_trade_value / price)

        if quantity <= 0:
            logger.warning(f"Position too small: price=₹{price}, max_trade=₹{max_trade_value}")
            return 0

        logger.debug(
            f"Position size: {quantity} shares × ₹{price:.2f} = "
            f"₹{quantity * price:.2f} "
            f"({(quantity * price / self.available_capital) * 100:.1f}% of capital)"
        )

        return quantity

    def calculate_stop_loss(self, entry_price: float, direction: str = "BUY") -> float:
        """
        Calculate stop-loss price.

        Args:
            entry_price: Entry price of the trade
            direction: 'BUY' for long, 'SELL' for short

        Returns:
            Stop-loss price
        """
        sl_amount = entry_price * (STOP_LOSS_PCT / 100)

        if direction == "BUY":
            stop_loss = entry_price - sl_amount
        else:
            stop_loss = entry_price + sl_amount

        return round(stop_loss, 2)

    def open_position(
        self,
        symbol: str,
        entry_price: float,
        quantity: int,
        direction: str = "BUY",
    ) -> Position:
        """Register a new open position."""
        stop_loss = self.calculate_stop_loss(entry_price, direction)
        position = Position(
            symbol=symbol,
            entry_price=entry_price,
            quantity=quantity,
            direction=direction,
            stop_loss=stop_loss,
            entry_time=str(date.today()),
        )

        self.open_positions.append(position)
        invested = entry_price * quantity
        self.available_capital -= invested

        logger.info(
            f"📈 Position opened: {direction} {quantity}x {symbol} "
            f"@ ₹{entry_price:.2f} | SL: ₹{stop_loss:.2f} | "
            f"Invested: ₹{invested:,.2f}"
        )

        return position

    def close_position(self, symbol: str, exit_price: float) -> Position | None:
        """Close an existing position and calculate P&L."""
        position = None
        for pos in self.open_positions:
            if pos.symbol == symbol:
                position = pos
                break

        if not position:
            logger.warning(f"No open position found for {symbol}")
            return None

        # Calculate P&L
        if position.direction == "BUY":
            pnl = (exit_price - position.entry_price) * position.quantity
        else:
            pnl = (position.entry_price - exit_price) * position.quantity

        position.pnl = round(pnl, 2)

        # Update capitals
        self.available_capital += (position.entry_price * position.quantity) + pnl
        self.daily_pnl += pnl
        self.total_pnl += pnl

        # Move to closed
        self.open_positions.remove(position)
        self.closed_positions.append(position)

        emoji = "✅" if pnl >= 0 else "❌"
        logger.info(
            f"{emoji} Position closed: {symbol} @ ₹{exit_price:.2f} | "
            f"P&L: ₹{pnl:+,.2f} | "
            f"Daily P&L: ₹{self.daily_pnl:+,.2f}"
        )

        return position

    def check_stop_losses(self, current_prices: dict) -> list:
        """
        Check if any open positions have hit their stop-loss.

        Args:
            current_prices: dict of {symbol: current_price}

        Returns:
            List of symbols that hit stop-loss
        """
        triggered = []

        for pos in self.open_positions:
            current = current_prices.get(pos.symbol)
            if current is None:
                continue

            if pos.direction == "BUY" and current <= pos.stop_loss:
                logger.warning(
                    f"🚨 STOP-LOSS triggered: {pos.symbol} "
                    f"(price: ₹{current}, SL: ₹{pos.stop_loss})"
                )
                triggered.append(pos.symbol)
            elif pos.direction == "SELL" and current >= pos.stop_loss:
                logger.warning(
                    f"🚨 STOP-LOSS triggered: {pos.symbol} "
                    f"(price: ₹{current}, SL: ₹{pos.stop_loss})"
                )
                triggered.append(pos.symbol)

        return triggered

    def get_portfolio_summary(self) -> dict:
        """Get a summary of the current portfolio state."""
        total_invested = sum(p.invested_value for p in self.open_positions)

        return {
            "initial_capital": self.initial_capital,
            "available_capital": round(self.available_capital, 2),
            "total_invested": round(total_invested, 2),
            "open_positions": len(self.open_positions),
            "closed_trades": len(self.closed_positions),
            "daily_pnl": round(self.daily_pnl, 2),
            "total_pnl": round(self.total_pnl, 2),
            "total_return_pct": round((self.total_pnl / self.initial_capital) * 100, 2),
        }
