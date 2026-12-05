"""T8: devbytes defensive first-page handling."""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import connectors.devbytes as dv


def _cfg():
    return {
        "sources": {
            "devbytes": {
                "enabled": True,
                "max_pages": 40,
                "delay_seconds": 0.0,
                "lookback_hours": 168,
            }
        },
        "project": {"lookback_hours": 48, "max_snippet_length": 300},
    }


def test_first_page_no_record_with_prev_url_continues(monkeypatch):
    """Page 0 has no record but has a prev_url -> continue to page 1 and collect."""
    call_count = {"n": 0}

    def fake_fetch(url, **kwargs):
        call_count["n"] += 1
        return MagicMock(text="<html></html>", status_code=200)

    def fake_parse(html, url, max_snippet):
        if call_count["n"] == 1:
            return None, "https://devbytes.co.in/news/page-2"
        return {
            "id": "some-slug",
            "title": "Test Article",
            "url": "https://devbytes.co.in/news/some-slug",
            "snippet": "test snippet",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "author": "DevBytes",
        }, None

    monkeypatch.setattr(dv, "fetch_response", fake_fetch)
    monkeypatch.setattr(dv, "parse_article_page", fake_parse)

    result = dv.extract(_cfg())
    assert result["status"] == "ok"
    assert result["count"] == 1
    assert call_count["n"] == 2


def test_first_page_no_record_no_prev_url_returns_skipped(monkeypatch):
    """Page 0 has no record and no prev_url -> return skipped."""

    def fake_fetch(url, **kwargs):
        return MagicMock(text="<html></html>", status_code=200)

    def fake_parse(html, url, max_snippet):
        return None, None

    monkeypatch.setattr(dv, "fetch_response", fake_fetch)
    monkeypatch.setattr(dv, "parse_article_page", fake_parse)

    result = dv.extract(_cfg())
    assert result["status"] == "skipped"
    assert result["count"] == 0