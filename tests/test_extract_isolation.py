import connectors.common
import pipeline.extract
from connectors.common import make_result


def _setup(monkeypatch, tmp_path, fake_connectors):
    """fake_connectors must be a dict {name: func} to match CONNECTORS."""
    monkeypatch.setattr(pipeline.extract, "CONNECTORS", fake_connectors)
    monkeypatch.setattr(
        pipeline.extract,
        "load_config",
        lambda: {"sources": {k: {"enabled": True} for k in fake_connectors}},
    )
    monkeypatch.setattr(pipeline.extract, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(connectors.common, "ROOT_DIR", tmp_path)


def test_missing_duration_is_filled(monkeypatch, tmp_path):
    def a(cfg):
        return {"source": "a", "status": "ok", "count": 1, "items": [{"id": "1"}]}

    _setup(monkeypatch, tmp_path, {"a": a})
    report = pipeline.extract.run_extraction()
    entry = next(e for e in report["sources"] if e["source"] == "a")
    assert entry["status"] == "ok"
    assert entry["duration_s"] is not None


def test_none_becomes_failed(monkeypatch, tmp_path):
    def b(cfg):
        return None

    _setup(monkeypatch, tmp_path, {"b": b})
    report = pipeline.extract.run_extraction()
    entry = next(e for e in report["sources"] if e["source"] == "b")
    assert entry["status"] == "failed"


def test_other_sources_still_run(monkeypatch, tmp_path):
    def b(cfg):
        return None

    def c(cfg):
        return make_result("c", "ok", [{"id": "2"}], 0.0)

    _setup(monkeypatch, tmp_path, {"b": b, "c": c})
    report = pipeline.extract.run_extraction()
    statuses = {e["source"]: e["status"] for e in report["sources"]}
    assert statuses["b"] == "failed"
    assert statuses["c"] == "ok"