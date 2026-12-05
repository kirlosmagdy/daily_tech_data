from datetime import datetime, timezone
import re
import time
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from connectors.common import cutoff_utc, fetch_response, make_result, save_raw
from pipeline.config import load_config

BASE_URL = "https://devbytes.co.in"
START_URL = f"{BASE_URL}/news"
DATE_RE = re.compile(r"^[A-Z][a-z]{2}\s+\d{1,2},\s+\d{4}$")
SLUG_RE = re.compile(r"""newsSidebar\([^,]+,\s*["']([^"']+)["']\)""")


# Parse a DevBytes news HTML page into an article record and the next "Previous" URL.
def parse_article_page(html: str, page_url: str, max_snippet: int = 300) -> tuple[dict | None, str | None]:
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    title = h1.get_text(" ", strip=True) if h1 else ""

    prose = soup.find("div", class_="prose")
    snippet = prose.get_text(" ", strip=True)[:max_snippet].strip() if prose else ""

    pub_dt = None
    for p in soup.find_all("p"):
        txt = p.get_text(" ", strip=True)
        if DATE_RE.match(txt):
            pub_dt = datetime.strptime(txt, "%b %d, %Y").replace(tzinfo=timezone.utc)
            break

    prev_url = None
    for a in soup.find_all("a", href=True):
        if a.get_text(" ", strip=True).lower() == "previous" and a["href"].startswith("/news/"):
            prev_url = urljoin(BASE_URL, a["href"])
            break

    if not title or not pub_dt:
        return None, prev_url

    canon_link = soup.find("link", rel="canonical")
    url = canon_link.get("href", "").strip() if canon_link else page_url
    if url.rstrip("/") == START_URL.rstrip("/"):
        aside = soup.find("aside", attrs={"x-data": True})
        match = SLUG_RE.search(aside.get("x-data", "")) if aside else None
        if match:
            url = f"{START_URL}/{match.group(1)}"

    # Drop the article shown at bare /news, it will appear tomorrow via the "Previous" link.
    if url.rstrip("/") == START_URL.rstrip("/"):
        return None, prev_url

    slug = url.rstrip("/").split("/")[-1]
    record = {
        "id": slug,
        "title": title,
        "url": url,
        "snippet": snippet,
        "published_at": pub_dt.isoformat(),
        "author": "DevBytes",
    }
    return record, prev_url


# Extract DevBytes articles by following "Previous" links up to the lookback cutoff.
def extract(cfg: dict) -> dict:
    start = time.time()
    src_cfg = cfg["sources"]["devbytes"]
    lookback = src_cfg.get("lookback_hours", cfg["project"]["lookback_hours"])
    cutoff = cutoff_utc(lookback)
    max_snippet = cfg["project"].get("max_snippet_length", 300)
    max_pages = min(int(src_cfg.get("max_pages", 40)), 40)
    delay_s = float(src_cfg.get("delay_seconds", 1.0))

    visited, seen_urls, items, errors = set(), set(), [], []
    url = START_URL

    for page_idx in range(max_pages):
        if not url or url in visited:
            break
        visited.add(url)
        try:
            resp = fetch_response(url, timeout=20, delay=delay_s if page_idx > 0 else 0.0, stop_on_status=(403, 429))
            if resp.status_code in (403, 429):
                return make_result("devbytes", "degraded", items, start, f"HTTP {resp.status_code} on {url}")
            record, prev_url = parse_article_page(resp.text, url, max_snippet)
            if not record:
                # First page with no record but a "Previous" link: try the previous page.
                if page_idx == 0 and prev_url:
                    url = prev_url
                    continue
                if page_idx == 0:
                    return make_result("devbytes", "skipped", [], start, "Page structure changed or date missing")
                break
            if datetime.fromisoformat(record["published_at"]) < cutoff:
                break
            if record["url"] not in seen_urls:
                seen_urls.add(record["url"])
                items.append(record)
            url = prev_url
        except Exception as exc:
            errors.append(f"{url}: {exc}")
            break

    if items and not errors:
        status = "ok"
    elif items:
        status = "partial"
    else:
        # Zero items inside the window is a valid ok state, not skipped.
        status = "ok" if not errors else "degraded"
    return make_result("devbytes", status, items, start, "; ".join(errors) if errors else None)


if __name__ == "__main__":
    save_raw(extract(load_config()))