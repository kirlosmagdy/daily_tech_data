import time
from unittest.mock import MagicMock, patch

import requests

from connectors import reddit_archive


def _resp(posts):
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {"data": posts}
    resp.raise_for_status = MagicMock()
    return resp


def _post(pid="p1", subreddit="dataengineering", score=20, age_hours=1, **extra):
    post = {
        "id": pid,
        "title": f"Post {pid}",
        "score": score,
        "created_utc": time.time() - age_hours * 3600,
        "num_comments": 3,
        "url": f"https://example.com/{pid}",
        "selftext": "body",
        "author": "user",
        "over_18": False,
    }
    post.update(extra)
    return post


def _cfg(subreddits=("dataengineering", "MachineLearning")):
    return {
        "sources": {
            "reddit": {
                "subreddits": list(subreddits),
                "lookback_hours": 72,
            }
        }
    }


def test_two_subreddits_ok():
    responses = {
        "dataengineering": [_post("a1"), _post("a2")],
        "MachineLearning": [_post("b1"), _post("b2")],
    }

    def fake_get(url, params=None, **kwargs):
        return _resp(responses[params["subreddit"]])

    with patch(
        "connectors.reddit_archive.requests.get", side_effect=fake_get
    ), patch("connectors.reddit_archive.time.sleep"):
        result = reddit_archive.extract(_cfg())

    assert result["status"] == "ok"
    assert result["count"] == 4
    for item in result["items"]:
        assert set(item) == {
            "id",
            "title",
            "text",
            "url",
            "author",
            "published_at",
            "score",
            "subreddit",
        }
        assert (
            item["url"]
            == f"https://www.reddit.com/r/{item['subreddit']}/comments/{item['id']}/"
        )


def test_one_subreddit_times_out_three_times_partial():
    def fake_get(url, params=None, **kwargs):
        if params["subreddit"] == "dataengineering":
            raise requests.Timeout("slow")
        return _resp([_post("b1")])

    with patch(
        "connectors.reddit_archive.requests.get", side_effect=fake_get
    ) as mock_get, patch("connectors.reddit_archive.time.sleep") as mock_sleep:
        result = reddit_archive.extract(_cfg())

    assert result["status"] == "partial"
    assert result["count"] == 1
    assert result["items"][0]["id"] == "b1"

    # 3 attempts for the failing subreddit + 1 successful call for the other.
    assert mock_get.call_count == 4
    # 5 s then 10 s between the three attempts (extract() also sleeps 2 s between subs).
    sleeps = [c.args[0] for c in mock_sleep.call_args_list]
    assert 5 in sleeps and 10 in sleeps


    
def test_every_request_fails():
    with patch(
        "connectors.reddit_archive.requests.get",
        side_effect=requests.Timeout("down"),
    ), patch("connectors.reddit_archive.time.sleep"):
        result = reddit_archive.extract(_cfg())

    assert result["status"] == "failed"
    assert result["items"] == []


def test_skip_rules():
    posts = [
        _post("keep"),
        _post("nsfw", over_18=True),
        _post("removed", selftext="[removed]"),
        _post("old", age_hours=73),
    ]

    with patch(
        "connectors.reddit_archive.requests.get", return_value=_resp(posts)
    ), patch("connectors.reddit_archive.time.sleep"):
        result = reddit_archive.extract(_cfg(subreddits=("dataengineering",)))

    assert result["status"] == "ok"
    assert result["count"] == 1
    assert result["items"][0]["id"] == "keep"


def test_plain_strips_markdown():
    raw = "[Live demo](https://x.io) **bold** \\- item &amp; more"
    assert reddit_archive._plain(raw) == "Live demo bold - item & more"