from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from connectors import dailydev, devbytes, rss


def _base_cfg():
    return {
        "project": {"lookback_hours": 48, "max_snippet_length": 300},
        "sources": {
            "dailydev": {
                "tags": ["t1", "t2", "t3", "t4", "t5"],
                "page_size": 25,
                "max_requests_per_run": 4,
            },
            "devbytes": {"max_pages": 10, "delay_seconds": 0.0},
        },
    }


def test_dailydev_missing_token_returns_degraded_without_request(monkeypatch):
    monkeypatch.setattr(dailydev, "load_dotenv", lambda: None)
    monkeypatch.delenv("DAILY_DEV_TOKEN", raising=False)

    called = {"count": 0}

    def _fake_get(*args, **kwargs):
        called["count"] += 1
        raise AssertionError("HTTP request should not be made without DAILY_DEV_TOKEN")

    monkeypatch.setattr(dailydev.requests, "get", _fake_get)
    res = dailydev.extract(_base_cfg())
    assert res["status"] == "degraded"
    assert called["count"] == 0


def test_dailydev_caps_requests_at_four(monkeypatch):
    monkeypatch.setattr(dailydev, "load_dotenv", lambda: None)
    monkeypatch.setenv("DAILY_DEV_TOKEN", "test-token")

    calls = {"count": 0}

    class _Resp:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"data": []}

    def _fake_get(*args, **kwargs):
        calls["count"] += 1
        return _Resp()

    monkeypatch.setattr(dailydev.requests, "get", _fake_get)
    res = dailydev.extract(_base_cfg())
    assert calls["count"] <= 4
    assert res["requests_made"] <= 4


def test_run_feeds_drops_old_and_undated_items(monkeypatch):
    recent_dt = datetime.now(timezone.utc) - timedelta(hours=2)
    old_dt = datetime.now(timezone.utc) - timedelta(hours=120)

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Test Feed</title>
        <item>
          <title>Fresh Post</title>
          <link>https://example.com/fresh?utm_source=x</link>
          <pubDate>{recent_dt.strftime("%a, %d %b %Y %H:%M:%S GMT")}</pubDate>
          <description>Recent body</description>
        </item>
        <item>
          <title>Old Post</title>
          <link>https://example.com/old</link>
          <pubDate>{old_dt.strftime("%a, %d %b %Y %H:%M:%S GMT")}</pubDate>
          <description>Too old</description>
        </item>
        <item>
          <title>Undated Post</title>
          <link>https://example.com/undated</link>
          <description>Missing date</description>
        </item>
      </channel>
    </rss>""".encode("utf-8")

    monkeypatch.setattr(rss, "fetch_response", lambda *args, **kwargs: SimpleNamespace(status_code=200, content=xml))
    res = rss.run_feeds([("Medium Feed", "https://example.com/feed")], "medium", _base_cfg())
    links = [i["link"] for i in res["items"]]
    assert links == ["https://example.com/fresh"]


def test_devbytes_stops_at_first_article_older_than_cutoff(monkeypatch):
    now = datetime.now(timezone.utc)
    d1 = (now - timedelta(hours=4)).strftime("%b %d, %Y")
    d2 = (now - timedelta(hours=10)).strftime("%b %d, %Y")
    d3 = (now - timedelta(hours=80)).strftime("%b %d, %Y")

    pages = {
        "https://devbytes.co.in/news": f"""
        <html><head><link rel="canonical" href="https://devbytes.co.in/news/p1"/></head>
        <body><h1>P1</h1><div class="prose">S1</div><p>{d1}</p>
        <a href="/news/p2">Previous</a></body></html>""",
        "https://devbytes.co.in/news/p2": f"""
        <html><head><link rel="canonical" href="https://devbytes.co.in/news/p2"/></head>
        <body><h1>P2</h1><div class="prose">S2</div><p>{d2}</p>
        <a href="/news/p3">Previous</a></body></html>""",
        "https://devbytes.co.in/news/p3": f"""
        <html><head><link rel="canonical" href="https://devbytes.co.in/news/p3"/></head>
        <body><h1>P3</h1><div class="prose">S3</div><p>{d3}</p>
        <a href="/news/p4">Previous</a></body></html>""",
    }
    fetched = []

    def _fake_fetch(url, *args, **kwargs):
        fetched.append(url)
        return SimpleNamespace(status_code=200, text=pages[url])

    monkeypatch.setattr(devbytes, "fetch_response", _fake_fetch)
    res = devbytes.extract(_base_cfg())
    assert [i["id"] for i in res["items"]] == ["p1", "p2"]
    assert fetched == [
        "https://devbytes.co.in/news",
        "https://devbytes.co.in/news/p2",
        "https://devbytes.co.in/news/p3",
    ]