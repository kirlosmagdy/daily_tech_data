import html
import re
import time
from datetime import datetime, timezone

import requests

from connectors.common import USER_AGENT, cutoff_utc, make_result

API_URL = "https://arctic-shift.photon-reddit.com/api/posts/search"
FIELDS = "id,title,score,created_utc,num_comments,url,selftext,author,over_18"


# Convert Reddit selftext from Markdown into plain text.
def _plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = html.unescape(text)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"\\(.)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _fetch(subreddit: str):
    """Fetch one subreddit; retry once on timeout, 422 or 5xx."""
    params = {
        "subreddit": subreddit,
        "limit": 25,
        "sort": "desc",
        "fields": FIELDS,
    }
    headers = {"User-Agent": USER_AGENT}

    for attempt in range(3):
        try:
            resp = requests.get(
                API_URL, params=params, headers=headers, timeout=20
            )
            if resp.status_code == 422 or 500 <= resp.status_code < 600:
                if attempt < 2:
                    time.sleep(5 if attempt == 0 else 10)
                    continue
                resp.raise_for_status()

            resp.raise_for_status()
            return (resp.json().get("data") or []), None

        except requests.Timeout:
            if attempt < 2:
                time.sleep(5 if attempt == 0 else 10)
                continue
            return [], "timeout"
        except requests.ConnectionError:
            if attempt < 2:
                time.sleep(5 if attempt == 0 else 10)
                continue
            return [], "connection error"
        except Exception as exc:
            return [], str(exc)

    return [], "request failed"


def _to_item(post: dict, subreddit: str, cutoff):
    """Convert an archive post to the pipeline item shape, or None to skip."""
    if post.get("over_18"):
        return None
    if post.get("selftext") in ("[removed]", "[deleted]"):
        return None

    ts = post.get("created_utc")
    if not ts:
        return None

    published = datetime.fromtimestamp(ts, tz=timezone.utc)
    if published < cutoff:
        return None

    pid = post.get("id") or ""
    return {
        "id": pid,
        "title": post.get("title") or "",
        "text": _plain(post.get("selftext") or ""),
        "url": f"https://www.reddit.com/r/{subreddit}/comments/{pid}/",
        "author": post.get("author") or "",
        "published_at": published.isoformat(),
        "score": int(post.get("score") or 0),
        "subreddit": subreddit,
    }


def extract(cfg: dict) -> dict:
    start = time.time()
    try:
        src = cfg["sources"]["reddit"]
        cutoff = cutoff_utc(src.get("lookback_hours", 72))

        items = []
        errors = []
        answered = False

        for sub in src.get("subreddits", []):
            posts, err = _fetch(sub)
            if err:
                errors.append(f"{sub}: {err}")
                time.sleep(2)
                continue

            answered = True
            for post in posts:
                item = _to_item(post, sub, cutoff)
                if item:
                    items.append(item)

            time.sleep(2)

        if not errors:
            status = "ok"
        elif answered:
            status = "partial"
        else:
            status = "failed"

        return make_result(
            "reddit", status, items, start, "; ".join(errors) or None
        )

    except Exception as exc:
        return make_result("reddit", "failed", [], start, str(exc))