"""
Helper Utilities — Date formatting, market hours, NSE holidays.
"""

from datetime import datetime, time
import pytz

from config.settings import (
    MARKET_OPEN_HOUR,
    MARKET_OPEN_MINUTE,
    MARKET_CLOSE_HOUR,
    MARKET_CLOSE_MINUTE,
    TIMEZONE,
)

IST = pytz.timezone(TIMEZONE)

# NSE Holidays 2025-2026 (update yearly)
NSE_HOLIDAYS = [
    "2025-01-26",  # Republic Day
    "2025-02-26",  # Maha Shivaratri
    "2025-03-14",  # Holi
    "2025-03-31",  # Id-Ul-Fitr
    "2025-04-10",  # Shri Mahavir Jayanti
    "2025-04-14",  # Dr. B.R. Ambedkar Jayanti
    "2025-04-18",  # Good Friday
    "2025-05-01",  # Maharashtra Day
    "2025-06-07",  # Id-Ul-Adha (Bakri Id)
    "2025-08-15",  # Independence Day
    "2025-08-16",  # Parsi New Year
    "2025-08-27",  # Ganesh Chaturthi
    "2025-10-02",  # Mahatma Gandhi Jayanti
    "2025-10-21",  # Diwali (Laxmi Pujan)
    "2025-10-22",  # Diwali Balipratipada
    "2025-11-05",  # Gurunanak Jayanti
    "2025-12-25",  # Christmas
    "2026-01-26",  # Republic Day
    "2026-03-10",  # Maha Shivaratri
    "2026-03-20",  # Id-Ul-Fitr
    "2026-03-25",  # Holi
    "2026-04-03",  # Good Friday
    "2026-04-14",  # Dr. B.R. Ambedkar Jayanti
    "2026-05-01",  # Maharashtra Day
    "2026-05-27",  # Id-Ul-Adha
    "2026-08-15",  # Independence Day
    "2026-10-02",  # Mahatma Gandhi Jayanti
    "2026-10-20",  # Dussehra
    "2026-11-09",  # Diwali (Laxmi Pujan)
    "2026-11-10",  # Diwali Balipratipada
    "2026-11-24",  # Gurunanak Jayanti
    "2026-12-25",  # Christmas
]


def get_ist_now():
    """Get current time in IST."""
    return datetime.now(IST)


def is_market_open():
    """Check if NSE/BSE market is currently open."""
    now = get_ist_now()

    # Check weekend
    if now.weekday() >= 5:  # Saturday=5, Sunday=6
        return False

    # Check NSE holidays
    date_str = now.strftime("%Y-%m-%d")
    if date_str in NSE_HOLIDAYS:
        return False

    # Check market hours: 9:15 AM - 3:30 PM IST
    market_open = time(MARKET_OPEN_HOUR, MARKET_OPEN_MINUTE)
    market_close = time(MARKET_CLOSE_HOUR, MARKET_CLOSE_MINUTE)
    current_time = now.time()

    return market_open <= current_time <= market_close


def is_trading_day(date_obj=None):
    """Check if a given date is a trading day (weekday + not a holiday)."""
    if date_obj is None:
        date_obj = get_ist_now().date()

    if date_obj.weekday() >= 5:
        return False

    date_str = date_obj.strftime("%Y-%m-%d")
    return date_str not in NSE_HOLIDAYS


def format_date(date_obj, fmt="%Y-%m-%d"):
    """Format a date object to string."""
    return date_obj.strftime(fmt)


def nse_symbol(stock_name):
    """Convert stock name to yfinance NSE symbol format."""
    return f"{stock_name}.NS"


def format_currency(amount):
    """Format amount in Indian Rupee style (e.g., ₹1,00,000.00)."""
    if amount < 0:
        return f"-₹{abs(amount):,.2f}"
    return f"₹{amount:,.2f}"


def calculate_pct_change(old_val, new_val):
    """Calculate percentage change between two values."""
    if old_val == 0:
        return 0.0
    return ((new_val - old_val) / old_val) * 100
