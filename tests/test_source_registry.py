from connectors.common import now_utc
from pipeline.config import load_config
from pipeline.extract import CONNECTORS
from pipeline.normalize import map_raw_item


def test_every_enabled_source_has_connector_and_mapper():
    cfg = load_config()
    enabled = [name for name, src in cfg["sources"].items() if src.get("enabled", False)]
    assert enabled, "No enabled sources found in config.yaml"

    for source in enabled:
        assert source in CONNECTORS, f"Missing connector for enabled source: {source}"
        record = map_raw_item(
            source,
            {},
            collected_at=now_utc().isoformat(),
            trust_weight=1.0,
            max_snippet=300,
        )
        assert record != {}, f"Missing map_raw_item branch for source: {source}"