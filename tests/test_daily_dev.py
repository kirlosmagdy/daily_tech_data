import pytest
from connectors import daily_dev
from pipeline.normalize import map_raw_item


CFG = {
    "sources": {
        "daily_dev": {
            "tags": ["data-engineering", "ai", "python"],
            "page_size": 25,
            "max_requests_per_run": 3,
        }
    }
}


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, headers=None):
        self.status_code = status_code
        self._json = json_data
        self.headers = headers or {}

    def json(self):
        return self._json

    def raise_for_status(self):
        pass


def test_429_degrades(monkeypatch):
    monkeypatch.setenv("DAILY_DEV_TOKEN", "test-token")

    def fake_get(url, **kwargs):
        return FakeResponse(
            status_code=429,
            json_data={"message": "Monthly quota reached"},
            headers={"retry-after": "3600"},
        )

    monkeypatch.setattr(daily_dev.requests, "get", fake_get)
    result = daily_dev.extract(CFG)

    assert result["status"] == "degraded"
    assert result["count"] == 0
    assert result["requests_made"] == 1
    err = result["error"] or ""
    assert "HTTP 429" in err
    assert "Monthly quota reached" in err
    assert "retry-after: 3600" in err


def test_endpoints_and_cap(monkeypatch):
    monkeypatch.setenv("DAILY_DEV_TOKEN", "test-token")

    urls = []

    def fake_get(url, **kwargs):
        urls.append(url)
        return FakeResponse(status_code=200, json_data={"data": []})

    monkeypatch.setattr(daily_dev.requests, "get", fake_get)
    result = daily_dev.extract(CFG)

    assert result["status"] == "ok"
    assert len(urls) == 3
    assert urls[0].endswith("/feeds/popular")
    assert urls[1].endswith("/feeds/tag/data-engineering")
    assert urls[2].endswith("/feeds/tag/ai")


def test_contract_keeps_date_score_tags():
    post = {
        "id": "abc123",
        "title": "A solid article about Apache Spark and data pipelines",
        "url": "https://example.com/spark-guide",
        "summary": "A guide to Spark pipelines for data engineers.",
        "createdAt": "2026-12-10T07:00:00+00:00",
        "numUpvotes": 12,
        "numComments": 3,
        "tags": ["data-engineering"],
        "source": {"name": "Jane"},
    }
    item = daily_dev.map_post(post)
    record = map_raw_item(
        "daily_dev",
        item,
        collected_at="2026-12-10T08:55:00Z",
        trust_weight=0.6,
        max_snippet=300,
    )
    assert record["published_at"]
    assert record["source_score"] == 12
    assert "data-engineering" in record["source_tags"]