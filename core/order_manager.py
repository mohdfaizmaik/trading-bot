"""
Order Manager — Orchestrates order execution for paper & live trading.
Bridges strategy signals with broker client and risk management.
"""

from loguru import logger
from datetime import datetime

from core.angel_client import AngelOneClient
from core.risk_manager import RiskManager
from core.data_fetcher import DataFetcher
from core.strategy import TradeSignal
from utils.logger import get_trade_logger
from config.settings import TRADING_MODE


trade_logger = get_trade_logger()


class OrderManager:
    """
    Handles order execution based on trade signals.
    Coordinates between strategy, risk manager, and broker client.
    """

    def __init__(self, risk_manager: RiskManager = None):
        self.broker = AngelOneClient()
        self.risk_manager = risk_manager or RiskManager()
        self.data_fetcher = DataFetcher()
        self.executed_orders = []

    def execute_signal(self, signal: TradeSignal) -> dict:
        """
        Execute a trade signal after risk checks.

        Args:
            signal: TradeSignal from the strategy

        Returns:
            dict with execution result
        """
        if signal.signal == "HOLD":
            return {"status": "SKIPPED", "reason": "HOLD signal — no action"}

        # Risk check
        can_trade, reason = self.risk_manager.can_trade()
        if not can_trade and signal.signal == "BUY":
            return {"status": "BLOCKED", "reason": reason}

        # Get current price
        price_info = self.data_fetcher.get_live_price(signal.symbol)
        current_price = price_info.get("price", 0)

        if current_price <= 0:
            return {
                "status": "FAILED",
                "reason": f"Could not fetch price for {signal.symbol}",
            }

        if signal.signal == "BUY":
            return self._execute_buy(signal, current_price)
        elif signal.signal == "SELL":
            return self._execute_sell(signal, current_price)

        return {"status": "UNKNOWN", "reason": "Unrecognized signal"}

    def _execute_buy(self, signal: TradeSignal, price: float) -> dict:
        """Execute a BUY order."""
        # Check if already holding this stock
        for pos in self.risk_manager.open_positions:
            if pos.symbol == signal.symbol:
                return {
                    "status": "SKIPPED",
                    "reason": f"Already holding {signal.symbol}",
                }

        # Calculate position size
        quantity = self.risk_manager.calculate_position_size(price)
        if quantity <= 0:
            return {"status": "BLOCKED", "reason": "Position too small or no capital"}

        # Place order via broker
        order_result = self.broker.place_order(
            symbol=signal.symbol,
            transaction_type="BUY",
            quantity=quantity,
            price=price,
            order_type="MARKET",
        )

        if order_result.get("status") in ["EXECUTED", "PLACED"]:
            # Register position in risk manager
            position = self.risk_manager.open_position(
                symbol=signal.symbol,
                entry_price=price,
                quantity=quantity,
                direction="BUY",
            )

            order_record = {
                "timestamp": datetime.now().isoformat(),
                "symbol": signal.symbol,
                "action": "BUY",
                "quantity": quantity,
                "price": price,
                "order_id": order_result.get("order_id"),
                "confidence": signal.confidence,
                "sentiment": signal.sentiment_score,
                "stop_loss": position.stop_loss,
            }
            self.executed_orders.append(order_record)

            trade_logger.info(
                f"BUY | {signal.symbol} | Qty: {quantity} | "
                f"Price: ₹{price:.2f} | SL: ₹{position.stop_loss:.2f} | "
                f"Sentiment: {signal.sentiment_score:+.2f} | "
                f"Confidence: {signal.confidence:.0%}"
            )

            return {"status": "EXECUTED", "order": order_record}
        else:
            return {"status": "FAILED", "reason": order_result.get("message")}

    def _execute_sell(self, signal: TradeSignal, price: float) -> dict:
        """Execute a SELL order (close existing position)."""

        # Find open position
        position = None
        for pos in self.risk_manager.open_positions:
            if pos.symbol == signal.symbol:
                position = pos
                break

        if not position:
            return {
                "status": "SKIPPED",
                "reason": f"No open position for {signal.symbol}",
            }

        # Place sell order
        order_result = self.broker.place_order(
            symbol=signal.symbol,
            transaction_type="SELL",
            quantity=position.quantity,
            price=price,
            order_type="MARKET",
        )

        if order_result.get("status") in ["EXECUTED", "PLACED"]:
            # Close position
            closed = self.risk_manager.close_position(signal.symbol, price)

            order_record = {
                "timestamp": datetime.now().isoformat(),
                "symbol": signal.symbol,
                "action": "SELL",
                "quantity": position.quantity,
                "price": price,
                "order_id": order_result.get("order_id"),
                "pnl": closed.pnl if closed else 0,
                "sentiment": signal.sentiment_score,
            }
            self.executed_orders.append(order_record)

            trade_logger.info(
                f"SELL | {signal.symbol} | Qty: {position.quantity} | "
                f"Price: ₹{price:.2f} | P&L: ₹{closed.pnl:+,.2f}"
            )

            return {"status": "EXECUTED", "order": order_record}
        else:
            return {"status": "FAILED", "reason": order_result.get("message")}

    def execute_signals(self, signals: list[TradeSignal]) -> list:
        """Execute multiple trade signals."""
        results = []
        for signal in signals:
            result = self.execute_signal(signal)
            results.append({"signal": str(signal), "result": result})
        return results

    def check_and_execute_stop_losses(self) -> list:
        """Check all open positions for stop-loss triggers and execute sells."""
        symbols = [pos.symbol for pos in self.risk_manager.open_positions]
        if not symbols:
            return []

        # Get current prices
        prices = {}
        for symbol in symbols:
            info = self.data_fetcher.get_live_price(symbol)
            if info.get("price", 0) > 0:
                prices[symbol] = info["price"]

        # Check stop losses
        triggered = self.risk_manager.check_stop_losses(prices)

        # Execute stop-loss sells
        results = []
        for symbol in triggered:
            sell_signal = TradeSignal(
                symbol=symbol,
                signal="SELL",
                sentiment_score=0,
                rsi=0,
                confidence=1.0,
                reasoning="Stop-loss triggered",
            )
            result = self.execute_signal(sell_signal)
            results.append(result)

        return results

    def get_order_summary(self) -> dict:
        """Get summary of all executed orders."""
        portfolio = self.risk_manager.get_portfolio_summary()
        return {
            **portfolio,
            "total_orders": len(self.executed_orders),
            "mode": TRADING_MODE,
            "orders": self.executed_orders[-10:],  # Last 10 orders
        }
