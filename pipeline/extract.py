import json
import time

from connectors import (
    daily_dev,
    devbytes,
    medium,
    reddit_archive,
)
from connectors.common import make_result, now_utc, save_raw
from pipeline.config import ROOT_DIR, load_config

CONNECTORS = {
    "medium": medium.extract,
    "daily_dev": daily_dev.extract,
    "devbytes": devbytes.extract,
    "reddit": reddit_archive.extract,
}


def _report_entry(name: str, result: dict) -> dict:
    return {
        "source": name,
        "status": result["status"],
        "count": result.get("count", 0),
        "duration_s": result.get("duration_s"),
        "error": result.get("error"),
        "collected_at": result.get("collected_at"),
    }


def run_extraction() -> dict:
    cfg = load_config()
    day = now_utc().strftime("%Y-%m-%d")
    report_sources = []

    for name, src_cfg in cfg["sources"].items():
        if src_cfg.get("enabled", False) and name not in CONNECTORS:
            print(
                f"[extract] WARNING: enabled source '{name}' has no connector; skipping."
            )

    for name, func in CONNECTORS.items():
        src_cfg = cfg["sources"].get(name, {})
        if not src_cfg.get("enabled", False):
            continue
        start = time.time()
        try:
            result = func(cfg)
            if (
                not isinstance(result, dict)
                or not all(k in result for k in ("source", "status", "items"))
            ):
                raise ValueError("connector returned an incomplete result")
            result.setdefault("count", len(result.get("items", [])))
            result.setdefault("duration_s", round(time.time() - start, 2))
            result.setdefault("error", None)
            result.setdefault("collected_at", now_utc().isoformat())
            save_raw(result, day)
            report_sources.append(_report_entry(name, result))
        except Exception as exc:
            result = make_result(name, "failed", [], start, f"Unhandled crash: {exc}")
            save_raw(result, day)
            report_sources.append(_report_entry(name, result))

    ok_count = sum(1 for s in report_sources if s["status"] == "ok")
    report = {
        "date": day,
        "generated_at": now_utc().isoformat(),
        "ok_sources": ok_count,
        "total_enabled": len(report_sources),
        "sources": report_sources,
    }
    report_path = ROOT_DIR / "data" / "raw" / day / "_run_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(
        f"\nRun Report saved -> {report_path.relative_to(ROOT_DIR)} "
        f"({ok_count}/{len(report_sources)} sources ok)"
    )
    return report


if __name__ == "__main__":
    run_extraction()