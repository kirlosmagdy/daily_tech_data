import pandas as pd

from connectors.common import now_utc
from pipeline import run


# Build one Silver row with all 18 columns set to safe defaults.
def _row(source: str, idx: int) -> dict:
    return {
        "source": source,
        "source_item_id": f"{source}-{idx}",
        "canonical_url": f"https://example.com/{source}/{idx}",
        "title": f"Sample {source} item {idx}",
        "snippet": "Test snippet for the purge filter.",
        "author": "test",
        "published_at": now_utc().isoformat(),
        "collected_at": now_utc().isoformat(),
        "source_score": 0,
        "comments_count": 0,
        "source_tags": ["test"],
        "domain": "example.com",
        "topics": ["data_engineering"],
        "tools_mentioned": [],
        "sentiment": 0.0,
        "trust_weight": 0.6,
        "rank_score": 0.0,
        "mentioned_in_sources": [source],
    }


# Verify sync_history_and_rebuild_duckdb keeps only rows from enabled sources.
def test_history_purge_keeps_only_enabled_sources(monkeypatch, tmp_path):
    silver = tmp_path / "silver_items.parquet"
    duckdb_file = tmp_path / "pulse.duckdb"

    rows = [
        _row("medium", 1),
        _row("daily_dev", 2),
        _row("hackernews", 3),
    ]
    pd.DataFrame(rows).to_parquet(silver, index=False)

    monkeypatch.setattr(run, "SILVER_PARQUET_PATH", silver)
    monkeypatch.setattr(run, "DUCKDB_PATH", duckdb_file)

    run.sync_history_and_rebuild_duckdb(90)

    kept = pd.read_parquet(silver)
    assert set(kept["source"].tolist()) == {"medium", "daily_dev"}
    assert len(kept) == 2