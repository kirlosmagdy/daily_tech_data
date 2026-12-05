from pipeline.notify import build_message, send_telegram


def test_no_new_items_message():
    items = [{"source": "medium", "origin": "medium", "title": "Old Post", "canonical_url": "https://example.com/1"}]
    msg = build_message(items, {"https://example.com/1"}, [{"source": "medium", "status": "ok", "count": 1}])
    assert "No new items." in msg
    assert "https://daily-tech-data.vercel.app" in msg


def test_thirty_long_items_within_limit():
    items = [
        {
            "source": "daily_dev",
            "origin": "web",
            "title": f"Very Long Article Title Number {i} " + ("x" * 180),
            "canonical_url": f"https://example.com/articles/{i}/" + ("a" * 80),
        }
        for i in range(30)
    ]
    sources = [{"source": "daily_dev", "status": "ok", "count": 30}]
    msg = build_message(items, set(), sources)
    assert len(msg) <= 4096


def test_html_escapes_ampersand_and_angle_brackets():
    items = [
        {
            "source": "devbytes",
            "origin": "devbytes",
            "title": "A & B <C> D",
            "canonical_url": "https://example.com/ab?x=1&y=2",
        }
    ]
    msg = build_message(items, set(), [{"source": "devbytes", "status": "ok", "count": 1}])
    assert "A &amp; B &lt;C&gt; D" in msg


def test_send_telegram_missing_token_returns_false(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert send_telegram("hello") is False


# --- T7: origin-based labels and (via daily.dev) ---


def test_daily_dev_item_on_x_shows_x_label_and_via():
    items = [{
        "source": "daily_dev",
        "origin": "x",
        "title": "A tweet",
        "canonical_url": "https://x.com/user/status/1",
    }]
    msg = build_message(items, set(), [{"source": "daily_dev", "status": "ok", "count": 1}])
    assert "[X]" in msg
    assert "(via daily.dev)" in msg
    assert "[daily_dev]" not in msg


def test_daily_dev_item_on_medium_shows_medium_label_and_via():
    items = [{
        "source": "daily_dev",
        "origin": "medium",
        "title": "A Medium post",
        "canonical_url": "https://medium.com/post",
    }]
    msg = build_message(items, set(), [{"source": "daily_dev", "status": "ok", "count": 1}])
    assert "[Medium]" in msg
    assert "(via daily.dev)" in msg


def test_daily_dev_item_on_reddit_shows_reddit_label_and_via():
    items = [{
        "source": "daily_dev",
        "origin": "reddit",
        "title": "A reddit thread",
        "canonical_url": "https://reddit.com/r/x/comments/1",
    }]
    msg = build_message(items, set(), [{"source": "daily_dev", "status": "ok", "count": 1}])
    assert "[Reddit]" in msg
    assert "(via daily.dev)" in msg


def test_daily_dev_item_on_web_shows_web_label_no_via():
    items = [{
        "source": "daily_dev",
        "origin": "web",
        "title": "Some blog post",
        "canonical_url": "https://example.com/post",
    }]
    msg = build_message(items, set(), [{"source": "daily_dev", "status": "ok", "count": 1}])
    assert "[Web]" in msg
    assert "(via daily.dev)" not in msg


def test_medium_source_no_via_label():
    # origin=medium AND source=medium → no via (source is not daily_dev)
    items = [{
        "source": "medium",
        "origin": "medium",
        "title": "A Medium blog post",
        "canonical_url": "https://medium.com/post",
    }]
    msg = build_message(items, set(), [{"source": "medium", "status": "ok", "count": 1}])
    assert "[Medium]" in msg
    assert "(via daily.dev)" not in msg


def test_origin_missing_falls_back_to_source():
    items = [{
        "source": "devto",
        "title": "A dev.to item",
        "canonical_url": "https://dev.to/post",
    }]
    msg = build_message(items, set(), [{"source": "devto", "status": "ok", "count": 1}])
    assert "[devto]" in msg