"""T2: get_origin — real origin of each item."""
from pipeline.config import load_config
from pipeline.export import get_origin

ORIGIN_DOMAINS = load_config()["origins"]


def _item(source: str, canonical_url: str = "", mentioned=None) -> dict:
    return {
        "source": source,
        "canonical_url": canonical_url,
        "mentioned_in_sources": mentioned or [],
    }


def test_daily_dev_with_x_link_gives_x():
    item = _item("daily_dev", "https://x.com/someone/status/123")
    assert get_origin(item, ORIGIN_DOMAINS) == "x"


def test_daily_dev_with_reddit_link_gives_reddit():
    item = _item("daily_dev", "https://reddit.com/r/dataengineering/comments/abc")
    assert get_origin(item, ORIGIN_DOMAINS) == "reddit"


def test_daily_dev_with_dataengineerthings_subdomain_gives_medium():
    item = _item("daily_dev", "https://blog.dataengineerthings.org/some-post")
    assert get_origin(item, ORIGIN_DOMAINS) == "medium"


def test_daily_dev_with_databricks_link_gives_web():
    item = _item("daily_dev", "https://databricks.com/blog/some-post")
    assert get_origin(item, ORIGIN_DOMAINS) == "web"


def test_devbytes_source_gives_devbytes():
    item = _item("devbytes", "https://devbytes.co.in/news/some-slug")
    assert get_origin(item, ORIGIN_DOMAINS) == "devbytes"


def test_daily_dev_with_www_x_link_gives_x():
    item = _item("daily_dev", "https://www.x.com/someone/status/456")
    assert get_origin(item, ORIGIN_DOMAINS) == "x"