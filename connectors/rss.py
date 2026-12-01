from datetime import datetime, timezone
import time
import feedparser
from connectors.common import cutoff_utc, fetch_response, make_result, parse_dt, save_raw
from pipeline.config import load_config


# Parse struct_time from feedparser into a UTC datetime.
def _entry_dt(entry: dict) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            return datetime(*st[:6], tzinfo=timezone.utc)
    return parse_dt(entry.get("published") or entry.get("updated"))


# Fetch entries from RSS/Atom feeds and keep only items within the lookback window.
def run_feeds(feeds: list[tuple[str, str]], source_name: str, cfg: dict, allow_fallback: bool = False) -> dict:
    start = time.time()
    lookback = cfg["sources"][source_name].get("lookback_hours", cfg["project"]["lookback_hours"])
    cutoff = cutoff_utc(lookback)
    seen, items, fallback_items, errors = set(), [], [], []
    degraded = False

    for i, (name, url) in enumerate(feeds):
        try:
            resp = fetch_response(
                url,
                timeout=20,
                delay=0.5 if i > 0 else 0.0,
                stop_on_status=(403, 429),
            )
            if resp.status_code in (403, 429):
                degraded = True
                errors.append(f"{name}: HTTP {resp.status_code}")
                break
            parsed = feedparser.parse(resp.content)
            for idx, entry in enumerate(parsed.entries):
                link = (entry.get("link") or "").split("?")[0]
                if not link or link in seen:
                    continue
                dt = _entry_dt(entry)
                if not dt:
                    continue
                # Do not truncate to 300 here; leave up to 2000 chars so normalize.py cleans HTML first.
                summary = (entry.get("summary") or entry.get("description") or "")[:2000]
                record = {
                    "feed_name": name,
                    "feed_url": url,
                    "id": entry.get("id") or link,
                    "title": (entry.get("title") or "").strip(),
                    "link": link,
                    "summary": summary,
                    "snippet": summary,
                    "author": (entry.get("author") or name).strip(),
                    "published_at": dt.isoformat(),
                    "tags": [t.get("term", "") for t in entry.get("tags", []) if t.get("term")],
                }
                if dt >= cutoff:
                    seen.add(link)
                    items.append(record)
                elif allow_fallback and idx < 2:
                    fallback_items.append(record)
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    if allow_fallback and len(items) < 15:
        for r in fallback_items:
            if r["link"] not in seen:
                seen.add(r["link"])
                items.append(r)

    if degraded:
        status = "degraded"
    elif items and not errors:
        status = "ok"
    elif items:
        status = "partial"
    else:
        status = "ok" if not errors else "failed"
    return make_result(source_name, status, items, start, "; ".join(errors) if errors else None)


# Extract recent entries from configured RSS/Atom feeds.
def extract(cfg: dict) -> dict:
    feeds = [(f["name"], f["url"]) for f in cfg["sources"]["rss"]["feeds"]]
    return run_feeds(feeds, "rss", cfg, allow_fallback=True)


if __name__ == "__main__":
    save_raw(extract(load_config()))