import argparse
import html
import json
import os
import pandas as pd
import requests
from connectors.common import logger, now_utc
from pipeline.config import ROOT_DIR, load_config

TELEGRAM_MAX_LEN = 4096
DEFAULT_SITE_URL = "https://daily-tech-data.vercel.app"
SITE_URL = os.getenv("SITE_URL", DEFAULT_SITE_URL).strip() or DEFAULT_SITE_URL
NEW_ITEMS_PATH = ROOT_DIR / "data" / "new_items.json"

ORIGIN_LABELS = {
    "x": "X",
    "reddit": "Reddit",
    "medium": "Medium",
    "devbytes": "DevBytes",
    "web": "Web",
}


# Load canonical URLs present in the existing Silver Parquet history before the current run.
def load_previous_urls() -> set[str]:
    parquet_path = ROOT_DIR / "data" / "history" / "silver_items.parquet"
    if not parquet_path.exists():
        return set()
    try:
        df = pd.read_parquet(parquet_path, columns=["canonical_url"])
        return {str(u) for u in df["canonical_url"].dropna().unique() if u}
    except Exception as exc:
        logger.warning("[notify] Could not read previous history: %s", exc)
        return set()


# Write items from today's feed whose canonical_url was not in previous_urls.
def write_new_items(
    today_items: list[dict],
    previous_urls: set[str],
    output_path=NEW_ITEMS_PATH,
) -> list[dict]:
    new_items = [
        item
        for item in today_items
        if item.get("canonical_url") and item["canonical_url"] not in previous_urls
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(new_items, ensure_ascii=False, indent=2), encoding="utf-8")
    return new_items


# Build HTML Telegram message for a successful run, trimmed to fit within 4096 characters.
def build_message(
    today_items: list[dict],
    previous_urls: set[str],
    sources_report: list[dict],
    site_url: str = SITE_URL,
) -> str:
    day = now_utc().strftime("%Y-%m-%d")
    new_items = [
        i
        for i in today_items
        if i.get("canonical_url") and i["canonical_url"] not in previous_urls
    ]

    if not new_items:
        return (
            f"<b>Daily Tech &amp; Data Pulse ({day})</b>\n"
            f"No new items.\n"
            f'<a href="{html.escape(site_url)}">Open site</a>'
        )

    header_lines = [
        f"<b>Daily Tech &amp; Data Pulse ({day}) — {len(new_items)} new</b>",
        *[
            f"• {html.escape(str(s.get('source', '')))}: {html.escape(str(s.get('status', '')))} ({s.get('count', 0)})"
            for s in sources_report
        ],
        "",
        "<b>Newest items:</b>",
    ]
    footer_line = f'\n<a href="{html.escape(site_url)}">View full feed</a>'

    body_lines = []
    for item in new_items[:10]:
        source = str(item.get("source") or "")
        origin = item.get("origin") or source
        label = ORIGIN_LABELS.get(origin, source)
        title = html.escape((item.get("title") or "").strip())
        url = html.escape((item.get("canonical_url") or "").strip())
        via = " (via daily.dev)" if source == "daily_dev" and origin in ("x", "reddit", "medium") else ""
        body_lines.append(f'• [{html.escape(label)}] <a href="{url}">{title}</a>{via}')

    while body_lines:
        msg = "\n".join(header_lines + body_lines) + footer_line
        if len(msg) <= TELEGRAM_MAX_LEN:
            return msg
        body_lines.pop()

    return ("\n".join(header_lines) + footer_line)[:TELEGRAM_MAX_LEN]


# Send a Telegram message via Bot API; log a warning on any error and never raise.
def send_telegram(text: str, token: str | None = None, chat_id: str | None = None) -> bool:
    bot_token = (token if token is not None else os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
    target_chat = (chat_id if chat_id is not None else os.getenv("TELEGRAM_CHAT_ID", "")).strip()
    if not bot_token or not target_chat:
        logger.warning("[notify] TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID missing; skipping notification.")
        return False

    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={
                "chat_id": target_chat,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=15,
        )
        resp.raise_for_status()
        return True
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        logger.warning("[notify] Telegram send failed: %s (HTTP %s)", type(exc).__name__, status)
        return False
    except Exception as exc:
        logger.warning("[notify] Telegram send failed: %s", type(exc).__name__)
        return False


# Send a short one-line failure alert if the workflow fails.
def send_failure_alert(run_url: str = "") -> bool:
    line = "Daily Tech &amp; Data Pulse run failed."
    if run_url:
        line += f' <a href="{html.escape(run_url)}">Run log</a>'
    return send_telegram(line)


# Read latest run report and write data/new_items.json without sending a message.
def write_run_new_items(previous_urls: set[str] | None = None) -> list[dict]:
    today_path = ROOT_DIR / "site" / "data" / "today.json"
    today_items = []
    if today_path.exists():
        today_items = json.loads(today_path.read_text(encoding="utf-8"))

    prev = previous_urls if previous_urls is not None else set()
    return write_new_items(today_items, prev)


# Notify from saved data/new_items.json and latest _run_report.json.
def notify_run(previous_urls: set[str] | None = None) -> bool:
    if previous_urls is not None:
        write_run_new_items(previous_urls)

    new_items = []
    if NEW_ITEMS_PATH.exists():
        new_items = json.loads(NEW_ITEMS_PATH.read_text(encoding="utf-8"))

    sources_report = []
    raw_root = ROOT_DIR / "data" / "raw"
    if raw_root.exists():
        raw_dirs = sorted([d for d in raw_root.iterdir() if d.is_dir()], reverse=True)
        for d in raw_dirs:
            rep_file = d / "_run_report.json"
            if rep_file.exists():
                sources_report = json.loads(rep_file.read_text(encoding="utf-8")).get("sources", [])
                break

    # Filter sources report to only enabled sources from config
    try:
        cfg = load_config()
        enabled_sources = {name for name, c in cfg["sources"].items() if c.get("enabled", False)}
        sources_report = [s for s in sources_report if s.get("source") in enabled_sources]
    except Exception:
        pass

    # Pass new_items as today_items with an empty previous_urls set since filtering already happened.
    msg = build_message(new_items, set(), sources_report)
    return send_telegram(msg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send Telegram notification for the latest run.")
    parser.parse_args()
    ok = notify_run()
    # The run should not fail just because Telegram failed to send.
    raise SystemExit(0)