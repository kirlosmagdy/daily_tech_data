"""T3: cap per origin per day, exercised through run_export."""
from unittest.mock import MagicMock

import pandas as pd
import pytest

import pipeline.export as export_mod


@pytest.fixture
def run_with_items(monkeypatch):
    """Run run_export with items; return the payload passed to write_json('today.json', ...)."""
    def _run(items):
        mock_con = MagicMock()
        mock_con.__enter__ = MagicMock(return_value=mock_con)
        mock_con.__exit__ = MagicMock(return_value=False)
        mock_con.execute = MagicMock(
            return_value=MagicMock(df=lambda: pd.DataFrame({"source": [], "last_success": []}))
        )

        def fake_query_records(con, sql, params=None):
            if "gold_today_feed" in sql:
                return [dict(x) for x in items]
            return []

        fake_path = MagicMock()
        fake_path.exists = lambda: True

        monkeypatch.setattr(export_mod, "query_records", fake_query_records)
        monkeypatch.setattr(export_mod, "duckdb", MagicMock(connect=lambda *a, **kw: mock_con))
        monkeypatch.setattr(export_mod, "DUCKDB_PATH", fake_path)
        monkeypatch.setattr(export_mod, "resolve_raw_dir", lambda: (None, MagicMock(exists=lambda: False)))

        captured = {}
        def fake_write_json(filename, payload):
            captured[filename] = payload
            return 0.1
        monkeypatch.setattr(export_mod, "write_json", fake_write_json)

        export_mod.run_export()
        return captured["today.json"]
    return _run


def _item(source, published_at, rank_score, url):
    return {
        "source": source,
        "canonical_url": url,
        "mentioned_in_sources": [],
        "published_at": published_at,
        "rank_score": rank_score,
    }


def test_same_origin_two_days_capped_per_day(run_with_items):
    day1 = "2026-12-04T10:00:00Z"
    day0 = "2026-12-03T10:00:00Z"
    items = [_item("medium", day1, i, f"https://medium.com/a{i}") for i in range(20)]
    items += [_item("medium", day0, i, f"https://medium.com/b{i}") for i in range(5)]

    today = run_with_items(items)

    day1_out = [x for x in today if x["published_at"][:10] == "2026-12-04"]
    day0_out = [x for x in today if x["published_at"][:10] == "2026-12-03"]
    assert len(day1_out) == 15
    assert len(day0_out) == 5
    assert len(today) == 20


def test_two_origins_same_day_capped_separately(run_with_items):
    day1 = "2026-12-04T10:00:00Z"
    items = [_item("medium", day1, i, f"https://medium.com/m{i}") for i in range(20)]
    items += [_item("daily_dev", day1, i, f"https://example.com/w{i}") for i in range(20)]

    today = run_with_items(items)

    medium_out = [x for x in today if x["origin"] == "medium"]
    web_out = [x for x in today if x["origin"] == "web"]
    assert len(medium_out) == 15
    assert len(web_out) == 15
    assert len(today) == 30