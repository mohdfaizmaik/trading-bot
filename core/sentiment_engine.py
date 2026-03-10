"""
Sentiment Engine — LLM-powered news sentiment analysis.
Fetches financial news from RSS feeds and scores sentiment using OpenAI.
"""

import feedparser
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from loguru import logger

from config.settings import OPENAI_API_KEY, OPENAI_MODEL


class SentimentEngine:
    """
    Analyzes financial news sentiment for NSE stocks using LLM.
    Scrapes news from RSS feeds and scores each headline from -1.0 to +1.0.
    """

    # RSS feed sources for Indian financial news
    NEWS_SOURCES = {
        "google_news": "https://news.google.com/rss/search?q={symbol}+stock+NSE&hl=en-IN&gl=IN",
        "economic_times": (
            "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"
        ),
        "moneycontrol": "https://www.moneycontrol.com/rss/MCtopnews.xml",
    }

    def __init__(self):
        self.openai_client = None
        self._init_openai()

    def _init_openai(self):
        """Initialize OpenAI client."""
        if not OPENAI_API_KEY or OPENAI_API_KEY == "your_openai_api_key":
            logger.warning(
                "OpenAI API key not configured. "
                "Sentiment analysis will use rule-based fallback."
            )
            return

        try:
            from openai import OpenAI

            self.openai_client = OpenAI(api_key=OPENAI_API_KEY)
            logger.info("✅ OpenAI client initialized for sentiment analysis")
        except ImportError:
            logger.warning("openai package not installed. Using rule-based sentiment.")

    def fetch_news(self, symbol: str, max_articles: int = 10) -> list:
        """
        Fetch recent news articles for a stock symbol.

        Returns:
            List of dicts with keys: title, source, published, link
        """
        articles = []

        # Fetch from Google News RSS
        try:
            url = self.NEWS_SOURCES["google_news"].format(symbol=symbol)
            feed = feedparser.parse(url)

            for entry in feed.entries[:max_articles]:
                articles.append(
                    {
                        "title": self._clean_text(entry.get("title", "")),
                        "source": "Google News",
                        "published": entry.get("published", ""),
                        "link": entry.get("link", ""),
                    }
                )
        except Exception as e:
            logger.warning(f"Google News RSS fetch failed for {symbol}: {e}")

        # Fetch from Economic Times RSS
        try:
            feed = feedparser.parse(self.NEWS_SOURCES["economic_times"])

            for entry in feed.entries[:5]:
                title = entry.get("title", "")
                if symbol.lower() in title.lower():
                    articles.append(
                        {
                            "title": self._clean_text(title),
                            "source": "Economic Times",
                            "published": entry.get("published", ""),
                            "link": entry.get("link", ""),
                        }
                    )
        except Exception as e:
            logger.warning(f"Economic Times RSS fetch failed: {e}")

        logger.info(f"Fetched {len(articles)} news articles for {symbol}")
        return articles

    def score_sentiment_llm(self, headlines: list, symbol: str) -> list:
        """
        Score sentiment of headlines using OpenAI LLM.

        Returns:
            List of dicts: {headline, score, reasoning}
            Score range: -1.0 (very bearish) to +1.0 (very bullish)
        """
        if not self.openai_client:
            return self.score_sentiment_rules(headlines, symbol)

        results = []

        prompt = f"""You are a financial sentiment analyst for the Indian stock market (NSE/BSE).
Analyze each news headline about {symbol} and provide a sentiment score.

Scoring guide:
- -1.0 = Very Bearish (major negative event, scandal, bankruptcy, major losses)
- -0.5 = Bearish (negative earnings, downgrades, regulatory issues)
- 0.0 = Neutral (routine news, no directional signal)
- +0.5 = Bullish (positive earnings, upgrades, expansion)
- +1.0 = Very Bullish (breakthrough deals, record results, major contracts)

For each headline, respond in this exact format (one per line):
SCORE: <score> | REASON: <brief reason>

Headlines:
"""
        for i, h in enumerate(headlines, 1):
            prompt += f"{i}. {h}\n"

        try:
            response = self.openai_client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise financial sentiment analyst. "
                        "Return only the requested format.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                max_tokens=500,
            )

            response_text = response.choices[0].message.content.strip()
            lines = response_text.split("\n")

            for i, line in enumerate(lines):
                if "SCORE:" in line:
                    try:
                        score_part = line.split("SCORE:")[1].split("|")[0].strip()
                        reason_part = (
                            line.split("REASON:")[1].strip()
                            if "REASON:" in line
                            else "N/A"
                        )
                        score = max(-1.0, min(1.0, float(score_part)))
                        results.append(
                            {
                                "headline": headlines[i] if i < len(headlines) else "",
                                "score": score,
                                "reasoning": reason_part,
                            }
                        )
                    except (ValueError, IndexError):
                        continue

        except Exception as e:
            logger.error(f"OpenAI sentiment analysis failed: {e}")
            return self.score_sentiment_rules(headlines, symbol)

        return results

    def score_sentiment_rules(self, headlines: list, symbol: str) -> list:
        """
        Fallback rule-based sentiment scoring (no API needed).
        Uses keyword matching for basic sentiment detection.
        """
        BULLISH_KEYWORDS = [
            "surge", "rally", "soar", "jump", "gain", "rise", "bull",
            "record", "high", "profit", "growth", "upgrade", "beat",
            "strong", "buy", "outperform", "expansion", "deal", "positive",
            "revenue up", "breakout", "dividend", "bonus", "stock split",
        ]

        BEARISH_KEYWORDS = [
            "crash", "plunge", "fall", "drop", "decline", "bear", "loss",
            "low", "sell", "downgrade", "cut", "weak", "slump", "tumble",
            "negative", "debt", "fraud", "scam", "investigation", "penalty",
            "default", "bankruptcy", "layoff", "warning", "miss",
        ]

        results = []

        for headline in headlines:
            headline_lower = headline.lower()
            bullish_count = sum(1 for kw in BULLISH_KEYWORDS if kw in headline_lower)
            bearish_count = sum(1 for kw in BEARISH_KEYWORDS if kw in headline_lower)

            total = bullish_count + bearish_count
            if total == 0:
                score = 0.0
            else:
                score = (bullish_count - bearish_count) / total
                score = max(-1.0, min(1.0, score))

            results.append(
                {
                    "headline": headline,
                    "score": round(score, 2),
                    "reasoning": f"Rule-based: {bullish_count} bullish, {bearish_count} bearish keywords",
                }
            )

        return results

    def analyze_stock(self, symbol: str) -> dict:
        """
        Full sentiment analysis pipeline for a single stock.

        Returns:
            dict: {symbol, avg_score, signal, num_articles, details}
        """
        # Fetch news
        articles = self.fetch_news(symbol)
        if not articles:
            return {
                "symbol": symbol,
                "avg_score": 0.0,
                "signal": "NEUTRAL",
                "num_articles": 0,
                "details": [],
                "message": "No news articles found",
            }

        # Score headlines
        headlines = [a["title"] for a in articles]
        scored = self.score_sentiment_llm(headlines, symbol)

        # Calculate average sentiment
        if scored:
            avg_score = sum(s["score"] for s in scored) / len(scored)
        else:
            avg_score = 0.0

        # Determine signal
        if avg_score >= 0.3:
            signal = "BULLISH"
        elif avg_score <= -0.3:
            signal = "BEARISH"
        else:
            signal = "NEUTRAL"

        result = {
            "symbol": symbol,
            "avg_score": round(avg_score, 3),
            "signal": signal,
            "num_articles": len(articles),
            "details": scored,
            "analyzed_at": datetime.now().isoformat(),
        }

        emoji = {"BULLISH": "🟢", "BEARISH": "🔴", "NEUTRAL": "🟡"}
        logger.info(
            f"{emoji.get(signal, '⚪')} {symbol} Sentiment: "
            f"{signal} (score: {avg_score:.3f}, articles: {len(articles)})"
        )

        return result

    def analyze_watchlist(self, symbols: list) -> list:
        """Analyze sentiment for multiple stocks."""
        results = []
        for symbol in symbols:
            result = self.analyze_stock(symbol)
            results.append(result)
        return results

    @staticmethod
    def _clean_text(text: str) -> str:
        """Clean HTML entities and extra whitespace from text."""
        text = BeautifulSoup(text, "html.parser").get_text()
        return " ".join(text.split())
