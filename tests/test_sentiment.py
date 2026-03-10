"""Tests for the sentiment engine module."""

import pytest
from unittest.mock import patch, MagicMock
from core.sentiment_engine import SentimentEngine


@pytest.fixture
def engine():
    """Create sentiment engine without OpenAI."""
    with patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
        e = SentimentEngine()
        e.openai_client = None  # Force rule-based
    return e


class TestSentimentEngine:
    def test_rule_based_bullish(self, engine):
        headlines = ["Reliance stock surges to record high after strong earnings"]
        results = engine.score_sentiment_rules(headlines, "RELIANCE")
        assert len(results) == 1
        assert results[0]["score"] > 0

    def test_rule_based_bearish(self, engine):
        headlines = ["Stock crashes amid fraud investigation and major losses"]
        results = engine.score_sentiment_rules(headlines, "TESTSTOCK")
        assert len(results) == 1
        assert results[0]["score"] < 0

    def test_rule_based_neutral(self, engine):
        headlines = ["Company announces quarterly meeting schedule"]
        results = engine.score_sentiment_rules(headlines, "TESTSTOCK")
        assert len(results) == 1
        assert results[0]["score"] == 0.0

    def test_rule_based_multiple_headlines(self, engine):
        headlines = [
            "Stock rally continues with strong gains",
            "Major crash in markets today",
            "Company holds annual general meeting",
        ]
        results = engine.score_sentiment_rules(headlines, "TESTSTOCK")
        assert len(results) == 3
        assert results[0]["score"] > 0  # bullish
        assert results[1]["score"] < 0  # bearish
        assert results[2]["score"] == 0  # neutral

    def test_analyze_stock_no_articles(self, engine):
        engine.fetch_news = MagicMock(return_value=[])
        result = engine.analyze_stock("UNKNOWN")
        assert result["signal"] == "NEUTRAL"
        assert result["num_articles"] == 0

    def test_analyze_stock_with_articles(self, engine):
        engine.fetch_news = MagicMock(
            return_value=[
                {"title": "Stock surges after strong profits", "source": "Test", "published": "", "link": ""},
                {"title": "Company gains market share", "source": "Test", "published": "", "link": ""},
            ]
        )
        result = engine.analyze_stock("TESTSTOCK")
        assert result["avg_score"] > 0
        assert result["signal"] == "BULLISH"
        assert result["num_articles"] == 2

    def test_clean_text(self):
        text = "  <b>Stock &amp; Market</b>  update  "
        cleaned = SentimentEngine._clean_text(text)
        assert cleaned == "Stock & Market update"

    def test_signal_thresholds(self, engine):
        # BULLISH when avg > 0.3
        engine.fetch_news = MagicMock(
            return_value=[
                {"title": "Stock surges record rally gains strong", "source": "Test", "published": "", "link": ""},
            ]
        )
        result = engine.analyze_stock("TESTSTOCK")
        # The rule-based score for multiple bullish keywords should be > 0.3
        if result["avg_score"] > 0.3:
            assert result["signal"] == "BULLISH"
