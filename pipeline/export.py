from datetime import date, datetime
import json
from pathlib import Path
from urllib.parse import urlparse

import duckdb
import numpy as np

from connectors.common import now_utc
from pipeline.config import ROOT_DIR, load_config
from pipeline.normalize import DUCKDB_PATH, resolve_raw_dir

SITE_DATA_DIR = ROOT_DIR / "site" / "data"


# Convert DuckDB/pandas types (timestamps, dates, numpy arrays) into JSON-serializable values.
def _to_serializable(val):
    if val is None:
        return None
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, np.ndarray):
        return val.tolist()
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        return None if not np.isfinite(val) else float(val)
    return val


# Execute a SQL query on DuckDB and return a list of JSON-ready dictionaries.
def query_records(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> list[dict]:
    df = con.execute(sql, params or []).df()
    records = []
    for row in df.to_dict(orient="records"):
        records.append({k: _to_serializable(v) for k, v in row.items()})
    return records


# Write data as compact JSON to site/data/{filename} and return the file size in KB.
def write_json(filename: str, payload: dict | list) -> float:
    SITE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = SITE_DATA_DIR / filename
    path.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    size_kb = round(path.stat().st_size / 1024, 1)
    if size_kb > 1024:
        raise ValueError(f"Exported file {filename} exceeds 1 MB limit ({size_kb} KB)")
    return size_kb


# Return the real origin of an item: x, reddit, medium, devbytes, or web (plan T2).
def get_origin(item: dict, origin_domains: dict) -> str:
    source = item.get("source") or ""
    if source in ("medium", "devbytes", "x", "reddit"):
        return source

    canonical_url = item.get("canonical_url") or ""
    host = ""
    if canonical_url:
        try:
            host = (urlparse(canonical_url).hostname or "").lower()
        except Exception:
            host = ""
    if host.startswith("www."):
        host = host[4:]

    if host:
        for origin_key, domains in origin_domains.items():
            for domain in domains:
                d = domain.lower()
                if host == d or host.endswith("." + d):
                    return origin_key

    mentioned = item.get("mentioned_in_sources") or []
    if "medium" in mentioned:
        return "medium"

    return "web"


# Export all Gold tables to site/data JSON files for the Next.js static site.
def run_export() -> dict:
    cfg = load_config()
    if not DUCKDB_PATH.exists():
        raise FileNotFoundError("DuckDB file not found. Run normalization and dbt build first.")

    run_report_map = {}
    try:
        _, raw_dir = resolve_raw_dir()
        report_file = raw_dir / "_run_report.json"
        if report_file.exists():
            rep = json.loads(report_file.read_text(encoding="utf-8"))
            run_report_map = {s["source"]: s for s in rep.get("sources", [])}
    except Exception:
        pass

    enabled_sources = {name for name, c in cfg["sources"].items() if c.get("enabled", False)}

    with duckdb.connect(str(DUCKDB_PATH), read_only=True) as con:
        today_items = query_records(con, "SELECT * FROM gold_today_feed ORDER BY published_at DESC, rank_score DESC")
        total_history_count = con.execute("SELECT COUNT(*) FROM gold_ranked_items").fetchone()[0]

        # Get the last successful run time for each source for the health report
        last_success_query = con.execute(
            "SELECT source, MAX(collected_at) as last_success FROM stg_silver_items GROUP BY source"
        ).df()
        last_success_map = dict(zip(last_success_query['source'], last_success_query['last_success']))

    # Step 3.1: Filter today_items to only enabled sources
    today_items = [x for x in today_items if x["source"] in enabled_sources]

    # T2: real origin of each item, stored in item["origin"]
    origin_domains = cfg.get("origins", {})
    for item in today_items:
        item["origin"] = get_origin(item, origin_domains)

    # Step 3.7 (T3): Cap per origin per day so no one day floods the feed.
    max_per_day = cfg.get("project", {}).get("max_items_per_origin_per_day", 15)
    buckets = {}
    for item in today_items:
        origin = item.get("origin") or item.get("source") or "web"
        day = (item.get("published_at") or "")[:10]
        buckets.setdefault((origin, day), []).append(item)

    capped_items = []
    for group in buckets.values():
        group.sort(key=lambda x: (x.get("rank_score") or 0, x.get("published_at") or ""), reverse=True)
        capped_items.extend(group[:max_per_day])

    capped_items.sort(key=lambda x: (x.get("published_at") or "", x.get("rank_score") or 0), reverse=True)
    today_items = capped_items

    # Step 3.2: Build sources.json from config and run report
    sources_health = []
    for src_name, src_cfg in cfg["sources"].items():
        if not src_cfg.get("enabled", False):
            continue
        live = run_report_map.get(src_name)
        status = live.get("status", "failed") if live else "failed"
        count = live.get("count", 0) if live else 0
        error = live.get("error") if live else None

        sources_health.append({
            "source": src_name,
            "tier": src_cfg.get("tier", "tier_3"),
            "trust_weight": cfg["trust_tiers"].get(src_cfg.get("tier"), 0.6),
            "status": status,
            "item_count": count,
            "last_run_status": status,
            "last_run_count": count,
            "last_run_error": error,
            "last_success_at": _to_serializable(last_success_map.get(src_name)),
        })
    sources_health.sort(key=lambda x: x["source"])

    generated_at = now_utc().isoformat()
    meta = {
        "project": cfg["project"]["name"],
        "version": cfg["project"]["version"],
        "generated_at": generated_at,
        "today_count": len(today_items),
        "total_history_count": total_history_count,
        "topics_count": len(cfg["topics"]),
        "ok_sources_count": sum(1 for s in sources_health if s["status"] == "ok"),
        "total_sources_count": len(sources_health),
    }

    # Phase 5: Only export today, sources, and meta to stop daily repo churn
    sizes = {
        "today.json": write_json("today.json", today_items),
        "sources.json": write_json("sources.json", sources_health),
        "meta.json": write_json("meta.json", meta),
    }

    print("\n=== Step 6.1 JSON Export Summary (site/data/) ===")
    for fname, kb in sizes.items():
        print(f"  - {fname:<16}: {kb:>6.1f} KB")
    return meta


if __name__ == "__main__":
    run_export()