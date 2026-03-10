# 🤖 Trading Bot — NSE/BSE Algo Trading with Sentiment Analysis

An intelligent Python trading bot for the **Indian stock market (NSE/BSE)** that combines **LLM-powered sentiment analysis** with **technical indicators** to generate trading signals.

## ✨ Features

| Feature | Description |
|---------|-------------|
| 📰 **Sentiment Analysis** | LLM-powered news sentiment scoring (OpenAI GPT) with rule-based fallback |
| 📊 **Technical Analysis** | RSI, MACD, Bollinger Bands for signal confirmation |
| 🔄 **Backtesting** | Historical strategy simulation with Sharpe ratio, drawdown, equity curves |
| 📝 **Paper Trading** | Risk-free simulated trading to test strategies |
| 🟢 **Live Trading** | Real order execution via Angel One SmartAPI (free) |
| 🛡️ **Risk Management** | Position sizing, stop-loss, daily loss limits, max position caps |

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd trading-bot
pip install -r requirements.txt
```

### 2. Configure API Keys
```bash
cp .env.example .env
# Edit .env with your credentials (optional for backtesting)
```

### 3. Run Commands
```bash
# Check sentiment for a stock
python main.py --sentiment RELIANCE TCS

# Get live prices
python main.py --price RELIANCE TCS INFY

# Scan watchlist for signals
python main.py --scan

# Backtest RSI strategy
python main.py --backtest --symbol RELIANCE --start 2024-01-01 --plot

# Paper trading (simulated)
python main.py --mode paper

# Live trading (⚠️ real money!)
python main.py --mode live
```

## 📁 Project Structure

```
trading-bot/
├── config/
│   └── settings.py            # Configuration & API keys
├── core/
│   ├── angel_client.py        # Angel One broker integration
│   ├── backtester.py          # Backtesting engine
│   ├── data_fetcher.py        # Market data (yfinance)
│   ├── order_manager.py       # Order execution orchestrator
│   ├── risk_manager.py        # Position sizing & risk rules
│   ├── sentiment_engine.py    # LLM sentiment analysis
│   └── strategy.py            # Trading strategy (Sentiment + RSI)
├── utils/
│   ├── helpers.py             # Market hours, holidays, formatting
│   └── logger.py              # Structured logging
├── tests/                     # Unit tests
├── data/                      # Cached market data
├── main.py                    # CLI entry point
└── requirements.txt
```

## 🧠 How It Works

```
News Headlines → LLM Sentiment Score (-1.0 to +1.0)
                          ↓
         Combine with RSI + MACD + Bollinger Bands
                          ↓
              Generate BUY / SELL / HOLD signal
                          ↓
              Risk Manager validates trade
                          ↓
         Execute via Angel One (paper or live)
```

## ⚠️ Disclaimer

This bot is for **educational purposes**. Trading in the stock market involves risk. Always do your own research and test thoroughly with paper trading before using real money.
