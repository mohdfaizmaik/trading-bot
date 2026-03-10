"""Tests for the risk manager module."""

import pytest
from core.risk_manager import RiskManager, Position


@pytest.fixture
def risk_mgr():
    """Create a risk manager with ₹1,00,000 capital."""
    return RiskManager(initial_capital=100000)


class TestRiskManager:
    def test_initial_state(self, risk_mgr):
        assert risk_mgr.initial_capital == 100000
        assert risk_mgr.available_capital == 100000
        assert len(risk_mgr.open_positions) == 0
        assert risk_mgr.daily_pnl == 0.0

    def test_can_trade_initially(self, risk_mgr):
        can, reason = risk_mgr.can_trade()
        assert can is True
        assert reason == "Trade allowed"

    def test_calculate_position_size(self, risk_mgr):
        quantity = risk_mgr.calculate_position_size(price=500)
        # 5% of 100000 = 5000, 5000/500 = 10 shares
        assert quantity == 10

    def test_calculate_position_size_expensive_stock(self, risk_mgr):
        quantity = risk_mgr.calculate_position_size(price=6000)
        # 5% of 100000 = 5000, 5000/6000 = 0 shares (too expensive)
        assert quantity == 0

    def test_calculate_stop_loss_buy(self, risk_mgr):
        sl = risk_mgr.calculate_stop_loss(1000, "BUY")
        assert sl == 980  # 2% below 1000

    def test_calculate_stop_loss_sell(self, risk_mgr):
        sl = risk_mgr.calculate_stop_loss(1000, "SELL")
        assert sl == 1020  # 2% above 1000

    def test_open_position(self, risk_mgr):
        pos = risk_mgr.open_position("RELIANCE", 2500, 2, "BUY")
        assert pos.symbol == "RELIANCE"
        assert pos.entry_price == 2500
        assert pos.quantity == 2
        assert risk_mgr.available_capital == 95000  # 100000 - 5000
        assert len(risk_mgr.open_positions) == 1

    def test_close_position_profit(self, risk_mgr):
        risk_mgr.open_position("RELIANCE", 2500, 2, "BUY")
        closed = risk_mgr.close_position("RELIANCE", 2600)
        assert closed.pnl == 200  # (2600-2500) * 2
        assert risk_mgr.daily_pnl == 200
        assert len(risk_mgr.open_positions) == 0

    def test_close_position_loss(self, risk_mgr):
        risk_mgr.open_position("RELIANCE", 2500, 2, "BUY")
        closed = risk_mgr.close_position("RELIANCE", 2400)
        assert closed.pnl == -200
        assert risk_mgr.daily_pnl == -200

    def test_max_positions_limit(self, risk_mgr):
        # Open 5 positions (max)
        for i in range(5):
            risk_mgr.open_position(f"STOCK{i}", 100, 1, "BUY")

        can, reason = risk_mgr.can_trade()
        assert can is False
        assert "Max open positions" in reason

    def test_check_stop_losses(self, risk_mgr):
        risk_mgr.open_position("RELIANCE", 2500, 2, "BUY")
        # SL should be at 2450 (2% below)

        # Price above SL — no trigger
        triggered = risk_mgr.check_stop_losses({"RELIANCE": 2480})
        assert len(triggered) == 0

        # Price below SL — trigger
        triggered = risk_mgr.check_stop_losses({"RELIANCE": 2440})
        assert "RELIANCE" in triggered

    def test_portfolio_summary(self, risk_mgr):
        risk_mgr.open_position("RELIANCE", 2500, 2, "BUY")
        summary = risk_mgr.get_portfolio_summary()

        assert summary["initial_capital"] == 100000
        assert summary["open_positions"] == 1
        assert summary["total_invested"] == 5000

    def test_position_invested_value(self):
        pos = Position(symbol="TCS", entry_price=3500, quantity=3, direction="BUY")
        assert pos.invested_value == 10500
