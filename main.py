#!/usr/bin/env python3
"""
Trading Bot — NSE/BSE Algo Trading with Sentiment Analysis
Main CLI entry point.

Usage:
    python main.py --mode paper --strategy sentiment    # Paper trading
    python main.py --mode live --strategy sentiment     # Live trading (caution!)
    python main.py --backtest --symbol RELIANCE         # Backtest a stock
    python main.py --sentiment RELIANCE                 # Check sentiment
    python main.py --price RELIANCE TCS INFY            # Get live prices
    python main.py --scan                               # Scan watchlist for signals
"""

import argparse
import sys
import os
import json
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import DEFAULT_WATCHLIST, TRADING_MODE, INITIAL_CAPITAL
from utils.logger import setup_logger
from loguru import logger


def cmd_sentiment(args):
    """Analyze sentiment for specified stock(s)."""
    from core.sentiment_engine import SentimentEngine

    engine = SentimentEngine()
    symbols = args.symbols

    print(f"\n{'='*60}")
    print(f"  🧠 SENTIMENT ANALYSIS")
    print(f"{'='*60}\n")

    for symbol in symbols:
        result = engine.analyze_stock(symbol)

        emoji = {"BULLISH": "🟢", "BEARISH": "🔴", "NEUTRAL": "🟡"}
        signal_emoji = emoji.get(result["signal"], "⚪")

        print(f"  {signal_emoji} {result['symbol']}")
        print(f"     Signal    : {result['signal']}")
        print(f"     Score     : {result['avg_score']:+.3f}")
        print(f"     Articles  : {result['num_articles']}")

        if result.get("details"):
            print(f"     Headlines :")
            for detail in result["details"][:5]:
                score_bar = "▰" * int(abs(detail['score']) * 10)
                prefix = "+" if detail["score"] >= 0 else "-"
                print(f"       {prefix}{score_bar} {detail['score']:+.2f} — {detail['headline'][:60]}")
        print()

    print(f"{'='*60}\n")


def cmd_price(args):
    """Get live prices for specified stocks."""
    from core.data_fetcher import DataFetcher

    fetcher = DataFetcher()
    symbols = args.symbols or DEFAULT_WATCHLIST

    print(f"\n{'='*60}")
    print(f"  📊 LIVE PRICES — {datetime.now().strftime('%d-%b-%Y %H:%M')}")
    print(f"{'='*60}\n")
    print(f"  {'Symbol':<15} {'Price':>10} {'Change':>10} {'%':>8}")
    print(f"  {'-'*43}")

    for symbol in symbols:
        info = fetcher.get_live_price(symbol)
        if info.get("error"):
            print(f"  {symbol:<15} {'Error':>10}")
            continue

        change = info.get("change", 0)
        emoji = "🟢" if change >= 0 else "🔴"
        print(
            f"  {emoji} {symbol:<13} "
            f"₹{info['price']:>8.2f} "
            f"{change:>+9.2f} "
            f"{info.get('change_pct', 0):>+7.2f}%"
        )

    print(f"\n{'='*60}\n")


def cmd_scan(args):
    """Scan watchlist for trading signals."""
    from core.strategy import TradingStrategy

    strategy = TradingStrategy()
    symbols = args.symbols if args.symbols else DEFAULT_WATCHLIST

    print(f"\n{'='*60}")
    print(f"  🔍 WATCHLIST SCAN — {datetime.now().strftime('%d-%b-%Y %H:%M')}")
    print(f"{'='*60}\n")

    signals = strategy.scan_watchlist(symbols)

    for signal in signals:
        print(f"  {signal}")
    print(f"\n{'='*60}\n")

    return signals


def cmd_backtest(args):
    """Run backtesting on a stock."""
    from core.backtester import Backtester

    backtester = Backtester(initial_capital=INITIAL_CAPITAL)

    symbol = args.symbol
    start = args.start or "2024-01-01"
    end = args.end or datetime.now().strftime("%Y-%m-%d")

    print(f"\n🔄 Running backtest for {symbol} ({start} → {end})...\n")

    result = backtester.run_sentiment_backtest(
        symbol=symbol,
        start_date=start,
        end_date=end,
    )

    # Save equity curve plot
    if args.plot:
        plot_path = f"data/{symbol}_equity_curve.png"
        backtester.plot_equity_curve(result, save_path=plot_path)

    return result


def cmd_trade(args):
    """Run trading bot (paper or live)."""
    from core.strategy import TradingStrategy
    from core.order_manager import OrderManager
    from core.risk_manager import RiskManager
    from utils.helpers import is_market_open

    mode = args.mode.upper()
    os.environ["TRADING_MODE"] = mode

    risk_manager = RiskManager()
    order_manager = OrderManager(risk_manager)
    strategy = TradingStrategy()

    symbols = DEFAULT_WATCHLIST

    print(f"\n{'='*60}")
    print(f"  🤖 TRADING BOT — {mode} MODE")
    print(f"  Capital: ₹{INITIAL_CAPITAL:,.2f}")
    print(f"  Watchlist: {', '.join(symbols[:5])}{'...' if len(symbols) > 5 else ''}")
    print(f"{'='*60}\n")

    if mode == "LIVE":
        print("⚠️  WARNING: LIVE trading mode. Real money will be used!")
        confirm = input("Type 'YES' to confirm: ")
        if confirm != "YES":
            print("❌ Live trading cancelled.")
            return

    # Run one trading cycle
    print("📡 Scanning for signals...")
    signals = strategy.scan_watchlist(symbols)

    # Execute signals
    buy_signals = [s for s in signals if s.signal == "BUY"]
    sell_signals = [s for s in signals if s.signal == "SELL"]

    if buy_signals:
        print(f"\n📈 Executing {len(buy_signals)} BUY signal(s)...")
        for signal in buy_signals:
            result = order_manager.execute_signal(signal)
            status = result.get("status", "UNKNOWN")
            emoji = "✅" if status == "EXECUTED" else "⚠️"
            print(f"  {emoji} {signal.symbol}: {status}")

    if sell_signals:
        print(f"\n📉 Executing {len(sell_signals)} SELL signal(s)...")
        for signal in sell_signals:
            result = order_manager.execute_signal(signal)
            status = result.get("status", "UNKNOWN")
            emoji = "✅" if status == "EXECUTED" else "⚠️"
            print(f"  {emoji} {signal.symbol}: {status}")

    # Check stop-losses
    order_manager.check_and_execute_stop_losses()

    # Print summary
    summary = order_manager.get_order_summary()
    print(f"\n{'='*60}")
    print(f"  📋 PORTFOLIO SUMMARY")
    print(f"{'='*60}")
    print(f"  Mode             : {summary['mode']}")
    print(f"  Available Capital : ₹{summary['available_capital']:,.2f}")
    print(f"  Open Positions   : {summary['open_positions']}")
    print(f"  Total Orders     : {summary['total_orders']}")
    print(f"  Daily P&L        : ₹{summary['daily_pnl']:+,.2f}")
    print(f"  Total P&L        : ₹{summary['total_pnl']:+,.2f}")
    print(f"{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(
        description="🤖 NSE/BSE Trading Bot with Sentiment Analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --sentiment RELIANCE TCS         Check sentiment
  python main.py --price RELIANCE TCS INFY        Get live prices
  python main.py --scan                           Scan watchlist
  python main.py --scan --symbols RELIANCE TCS    Scan specific stocks
  python main.py --backtest --symbol RELIANCE     Backtest RSI strategy
  python main.py --mode paper                     Paper trading
        """,
    )

    # Command modes
    parser.add_argument(
        "--sentiment",
        nargs="+",
        dest="sentiment_symbols",
        metavar="SYMBOL",
        help="Analyze sentiment for stock(s)",
    )
    parser.add_argument(
        "--price",
        nargs="*",
        dest="price_symbols",
        metavar="SYMBOL",
        help="Get live price for stock(s)",
    )
    parser.add_argument(
        "--scan",
        action="store_true",
        help="Scan watchlist for trading signals",
    )
    parser.add_argument(
        "--backtest",
        action="store_true",
        help="Run backtest",
    )
    parser.add_argument(
        "--mode",
        choices=["paper", "live"],
        help="Run trading bot in paper/live mode",
    )

    # Options
    parser.add_argument("--symbol", help="Stock symbol for backtest")
    parser.add_argument("--symbols", nargs="+", help="Stock symbols for scan")
    parser.add_argument("--start", help="Backtest start date (YYYY-MM-DD)")
    parser.add_argument("--end", help="Backtest end date (YYYY-MM-DD)")
    parser.add_argument(
        "--plot", action="store_true", help="Save equity curve plot (backtest)"
    )

    args = parser.parse_args()

    # Route to appropriate command
    if args.sentiment_symbols:
        args.symbols = args.sentiment_symbols
        cmd_sentiment(args)
    elif args.price_symbols is not None:
        args.symbols = args.price_symbols
        cmd_price(args)
    elif args.scan:
        cmd_scan(args)
    elif args.backtest:
        if not args.symbol:
            parser.error("--backtest requires --symbol")
        cmd_backtest(args)
    elif args.mode:
        cmd_trade(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
