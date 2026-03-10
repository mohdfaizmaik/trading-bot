"""
Logger — Structured logging with loguru.
Separate log files for trades, errors, and general info.
"""

import sys
from loguru import logger
from config.settings import LOGS_DIR


def setup_logger():
    """Configure loguru with console + file outputs."""
    # Remove default handler
    logger.remove()

    # Console output — colorful, concise
    logger.add(
        sys.stderr,
        format=(
            "<green>{time:HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan> | "
            "<level>{message}</level>"
        ),
        level="INFO",
        colorize=True,
    )

    # General log file — all levels
    logger.add(
        LOGS_DIR / "trading_bot.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level="DEBUG",
        rotation="10 MB",
        retention="30 days",
        compression="zip",
    )

    # Trade-specific log file
    logger.add(
        LOGS_DIR / "trades.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        level="INFO",
        rotation="5 MB",
        retention="90 days",
        filter=lambda record: "TRADE" in record["extra"].get("category", ""),
    )

    # Error log file
    logger.add(
        LOGS_DIR / "errors.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}\n{exception}",
        level="ERROR",
        rotation="5 MB",
        retention="60 days",
    )

    return logger


def get_trade_logger():
    """Get a logger instance that writes to the trades log."""
    return logger.bind(category="TRADE")


# Initialize logger on import
setup_logger()
