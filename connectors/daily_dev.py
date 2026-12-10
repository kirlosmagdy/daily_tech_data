"""daily.dev connector: fetches recent posts from the public API."""
from __future__ import annotations

import os
from typing import Any

import requests

from connectors.common import logger


API_BASE = "https://api.daily.dev/public/v1"
USER_AGENT = "daily-tech-data/1.0"


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }


def map_post(post: dict[str, Any]) -> dict[str, Any]:
    """Map one API post to the raw-item shape used by the Silver layer."""
    author = post.get("author")
    author_name = author.get("name") if isinstance(author, dict) else None
    return {
        "id": str(post.get("id") or ""),
        "source": "daily_dev",
        "title": (post.get("title") or "").strip(),
        "url": (post.get("url") or "").strip(),
        "summary": (post.get("summary") or "").strip(),
        "author": author_name,
        "published_at": post.get("createdAt") or post.get("publishedAt"),
    }


def extract(config: dict[str, Any]) -> dict[str, Any]:
    cfg = config.get("sources", {}).get("daily_dev", {})
    token = os.environ.get("DAILY_DEV_TOKEN", "").strip()
    if not token:
        return {
            "source": "daily_dev",
            "status": "degraded",
            "count": 0,
            "items": [],
            "error": "DAILY_DEV_TOKEN not set",
        }

    tags = cfg.get("tags") or []
    page_size = int(cfg.get("page_size", 25))
    max_requests = int(cfg.get("max_requests_per_run", 3))
    headers = _headers(token)

    items: list[dict[str, Any]] = []
    errors: list[str] = []
    requests_made = 0
    seen: set[str] = set()
    access_degraded = False

    for tag in tags:
        if requests_made >= max_requests:
            break
        requests_made += 1
        try:
            response = requests.get(
                f"{API_BASE}/posts",
                headers=headers,
                params={"tag": tag, "limit": page_size},
                timeout=20,
            )

            # Surface the remaining monthly quota on every response.
            remaining = response.headers.get("x-ratelimit-remaining")
            if remaining is not None:
                logger.info("daily.dev quota remaining: %s", remaining)

            if response.status_code in (401, 403, 429):
                reason = f"HTTP {response.status_code}"
                try:
                    body = response.json()
                    api_msg = body.get("message")
                    if api_msg:
                        reason += f" - {api_msg}"
                except Exception:
                    pass
                retry_after = response.headers.get("retry-after")
                if retry_after:
                    reason += f" (retry-after: {retry_after}s)"
                errors.append(f"{tag}: {reason}; stopping daily.dev requests.")
                access_degraded = True
                break

            response.raise_for_status()
            payload = response.json()
            posts = payload.get("data", [])
            if not isinstance(posts, list):
                raise ValueError("API response field 'data' is not a list.")
            for post in posts:
                item = map_post(post)
                if item["id"] and item["url"] and item["id"] not in seen:
                    seen.add(item["id"])
                    items.append(item)
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"{tag}: {exc}")

    if access_degraded:
        status = "degraded"
    elif items and not errors:
        status = "ok"
    elif items:
        status = "partial"
    else:
        status = "degraded"

    return {
        "source": "daily_dev",
        "status": status,
        "count": len(items),
        "items": items,
        "error": "; ".join(errors) if errors else None,
    }