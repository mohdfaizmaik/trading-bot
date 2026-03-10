"""
Angel One SmartAPI Client — Broker integration for live/paper trading.
Handles authentication, order placement, and portfolio management.
"""

from loguru import logger
from config.settings import (
    ANGEL_API_KEY,
    ANGEL_CLIENT_ID,
    ANGEL_PASSWORD,
    ANGEL_TOTP_SECRET,
    TRADING_MODE,
)


class AngelOneClient:
    """
    Wrapper around Angel One SmartAPI.
    Supports both LIVE and PAPER trading modes.
    In PAPER mode, all orders are simulated in-memory.
    """

    def __init__(self):
        self.mode = TRADING_MODE
        self.smart_api = None
        self.is_authenticated = False

        # Paper trading state
        self._paper_orders = []
        self._paper_order_id = 1000

        if self.mode == "LIVE":
            self._init_live_client()
        else:
            logger.info("🟡 Running in PAPER trading mode — no real orders will be placed")

    def _init_live_client(self):
        """Initialize Angel One SmartAPI for live trading."""
        if not all([ANGEL_API_KEY, ANGEL_CLIENT_ID, ANGEL_PASSWORD]):
            logger.error(
                "Angel One credentials not configured. "
                "Set ANGEL_API_KEY, ANGEL_CLIENT_ID, ANGEL_PASSWORD in .env"
            )
            return

        try:
            from SmartApi import SmartConnect
            import pyotp

            self.smart_api = SmartConnect(api_key=ANGEL_API_KEY)

            # Generate TOTP for 2FA
            totp = pyotp.TOTP(ANGEL_TOTP_SECRET).now() if ANGEL_TOTP_SECRET else ""

            # Login
            data = self.smart_api.generateSession(
                ANGEL_CLIENT_ID, ANGEL_PASSWORD, totp
            )

            if data["status"]:
                self.is_authenticated = True
                auth_token = data["data"]["jwtToken"]
                self.smart_api.getProfile(auth_token)
                logger.info("✅ Angel One SmartAPI authenticated successfully")
            else:
                logger.error(f"Angel One login failed: {data.get('message', 'Unknown error')}")

        except ImportError:
            logger.error(
                "smartapi-python not installed. "
                "Run: pip install smartapi-python"
            )
        except Exception as e:
            logger.error(f"Angel One connection error: {e}")

    def place_order(
        self,
        symbol: str,
        transaction_type: str,  # "BUY" or "SELL"
        quantity: int,
        price: float = 0,
        order_type: str = "MARKET",
        product_type: str = "INTRADAY",
        exchange: str = "NSE",
    ) -> dict:
        """
        Place a buy/sell order.

        Args:
            symbol: Stock trading symbol
            transaction_type: 'BUY' or 'SELL'
            quantity: Number of shares
            price: Limit price (0 for market orders)
            order_type: 'MARKET', 'LIMIT', 'SL', 'SL-M'
            product_type: 'INTRADAY', 'DELIVERY', 'MARGIN'
            exchange: 'NSE' or 'BSE'

        Returns:
            dict with order_id and status
        """
        order_params = {
            "symbol": symbol,
            "transaction_type": transaction_type,
            "quantity": quantity,
            "price": price,
            "order_type": order_type,
            "product_type": product_type,
            "exchange": exchange,
        }

        if self.mode == "PAPER":
            return self._paper_order(order_params)
        else:
            return self._live_order(order_params)

    def _paper_order(self, params: dict) -> dict:
        """Simulate order execution for paper trading."""
        order_id = f"PAPER_{self._paper_order_id}"
        self._paper_order_id += 1

        order = {
            "order_id": order_id,
            "status": "EXECUTED",
            **params,
            "fill_price": params["price"],
            "message": "Paper trade executed successfully",
        }
        self._paper_orders.append(order)

        logger.info(
            f"📝 PAPER {params['transaction_type']}: "
            f"{params['quantity']}x {params['symbol']} "
            f"@ ₹{params['price']:.2f}"
        )

        return order

    def _live_order(self, params: dict) -> dict:
        """Place a real order via Angel One SmartAPI."""
        if not self.is_authenticated:
            return {"order_id": None, "status": "FAILED", "message": "Not authenticated"}

        try:
            order_params = {
                "variety": "NORMAL",
                "tradingsymbol": params["symbol"],
                "symboltoken": self._get_token(params["symbol"], params["exchange"]),
                "transactiontype": params["transaction_type"],
                "exchange": params["exchange"],
                "ordertype": params["order_type"],
                "producttype": params["product_type"],
                "duration": "DAY",
                "price": str(params["price"]),
                "quantity": str(params["quantity"]),
            }

            response = self.smart_api.placeOrder(order_params)
            logger.info(
                f"🟢 LIVE {params['transaction_type']}: "
                f"{params['quantity']}x {params['symbol']} — Order ID: {response}"
            )

            return {
                "order_id": response,
                "status": "PLACED",
                "message": "Order placed successfully",
            }

        except Exception as e:
            logger.error(f"Order placement failed: {e}")
            return {"order_id": None, "status": "FAILED", "message": str(e)}

    def _get_token(self, symbol: str, exchange: str = "NSE") -> str:
        """Get instrument token for a symbol (required by Angel One API)."""
        try:
            search_result = self.smart_api.searchScrip(exchange, symbol)
            if search_result and search_result.get("data"):
                return search_result["data"][0]["symboltoken"]
        except Exception:
            pass
        return ""

    def get_positions(self) -> list:
        """Get current open positions."""
        if self.mode == "PAPER":
            return self._paper_orders
        try:
            return self.smart_api.position() or []
        except Exception as e:
            logger.error(f"Error fetching positions: {e}")
            return []

    def get_holdings(self) -> list:
        """Get portfolio holdings."""
        if self.mode == "PAPER":
            return []
        try:
            return self.smart_api.holding() or []
        except Exception as e:
            logger.error(f"Error fetching holdings: {e}")
            return []

    def get_order_history(self) -> list:
        """Get today's order history."""
        if self.mode == "PAPER":
            return self._paper_orders
        try:
            return self.smart_api.orderBook() or []
        except Exception as e:
            logger.error(f"Error fetching order history: {e}")
            return []
