from pipeline.notify import build_message, send_telegram


def test_no_new_items_message():
    items = [{"source": "medium", "title": "Old Post", "canonical_url": "https://example.com/1"}]
    msg = build_message(items, {"https://example.com/1"}, [{"source": "medium", "status": "ok", "count": 1}])
    assert "No new items." in msg
    assert "https://daily-tech-data.vercel.app" in msg

def test_thirty_long_items_within_limit():
    items = [
        {
            "source": "daily_dev",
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