"""T4: shorten_title + clean_snippet + x.com snippet empty."""
from pipeline.normalize import clean_snippet, shorten_title, map_raw_item


# 1. Medium "Continue reading on …" boilerplate is removed.
def test_continue_reading_removed():
    text = "Bad news doesn't age well, and neither does bad data. Continue reading on Data Engineer Things »"
    assert clean_snippet(text, 300) == "Bad news doesn't age well, and neither does bad data."


# 2. "Not a Medium member? …" sentence is removed.
def test_not_a_medium_member_removed():
    text = "This is a great article. Not a Medium member? Read this story for free"
    result = clean_snippet(text, 300)
    assert "Not a Medium member" not in result
    assert result == "This is a great article."


# 3. Junk phrases ("extracted page") give an empty snippet.
def test_extracted_page_returns_empty():
    text = "The extracted page holds only sidebar links and a monthly archive list."
    assert clean_snippet(text, 300) == ""


# 4. A 600-character title becomes at most 141 chars ending in "…".
def test_long_title_shortened():
    title = "a" * 600
    result = shorten_title(title, 140)
    assert len(result) <= 141
    assert result.endswith("…")


# 5. A 60-character title is unchanged.
def test_short_title_unchanged():
    title = "x" * 60
    assert shorten_title(title, 140) == title


# 6. A daily_dev item whose link is on x.com has an empty snippet.
def test_daily_dev_x_link_empty_snippet():
    item = {
        "url": "https://x.com/someone/status/123",
        "title": "Some tweet title that is long enough to pass the title length filter",
        "summary": "This is the tweet summary text that should be ignored",
        "id": "123",
        "publishedAt": "2026-12-05T10:00:00Z",
    }
    rec = map_raw_item("daily_dev", item, collected_at="2026-12-05T11:00:00Z", trust_weight=0.6, max_snippet=300)
    assert rec["snippet"] == ""


# 7. A reddit archive item maps to a record whose canonical_url is the Reddit URL and whose source is "reddit".
def test_reddit_map_raw_item():
    item = {
        "id": "abc123",
        "title": "A useful Reddit post about data pipelines",
        "text": "Some text",
        "url": "https://www.reddit.com/r/dataengineering/comments/abc123/",
        "author": "someone",
        "published_at": "2026-12-06T10:00:00+00:00",
        "score": 42,
        "subreddit": "dataengineering",
    }
    rec = map_raw_item("reddit", item, collected_at="2026-12-06T11:00:00Z", trust_weight=0.6, max_snippet=300)
    assert rec["source"] == "reddit"
    assert rec["canonical_url"] == "https://reddit.com/r/dataengineering/comments/abc123"