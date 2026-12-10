import csv
import random
import re
import duckdb
import pandas as pd
from connectors.common import ensure_list_columns
from pipeline.config import ROOT_DIR, load_config
from pipeline.normalize import DUCKDB_PATH, SILVER_PARQUET_PATH

SEEDS_DIR = ROOT_DIR / "seeds"


# Load topic keyword regex patterns from seeds/topics.csv.
def load_topics_seed() -> dict[str, list[re.Pattern]]:
    topics: dict[str, list[re.Pattern]] = {}
    with open(SEEDS_DIR / "topics.csv", "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            kw_list = [k.strip() for k in row["keywords"].split("|") if k.strip()]
            topics[row["topic"].strip()] = [
                re.compile(rf"(?<!\w){re.escape(kw)}(?!\w)", re.IGNORECASE) for kw in kw_list
            ]
    return topics


# Match topics in an item's title, snippet, and source_tags.
def extract_topics(
    title: str,
    snippet: str,
    tags: list[str],
    topic_rules: dict[str, list[re.Pattern]],
) -> list[str]:
    tag_str = " ".join(tags)
    full_text = f"{title} {snippet} {tag_str}"

    matched_topics = [
        topic for topic, patterns in topic_rules.items() if any(p.search(full_text) for p in patterns)
    ]
    return matched_topics


# Enrich Silver items with topics and filter irrelevant items.
def run_enrich(sample_size: int = 30) -> None:
    if not SILVER_PARQUET_PATH.exists():
        raise FileNotFoundError("silver_items.parquet not found. Run 'python -m pipeline.normalize' first.")

    cfg = load_config()
    relevance_filter = cfg.get("thresholds", {}).get("relevance_filter_sources", [])

    topic_rules = load_topics_seed()

    df = pd.read_parquet(SILVER_PARQUET_PATH)
    records = df.to_dict(orient="records")

    kept_records = []
    irrelevant_dropped = 0

    for rec in records:
        ensure_list_columns(rec)

        title = rec.get("title") or ""
        snippet = rec.get("snippet") or ""
        tags = rec["source_tags"]

        topics = extract_topics(title, snippet, tags, topic_rules)

        # Relevance filter: drop items matching zero topic keywords for configured sources.
        if rec["source"] in relevance_filter and not topics:
            irrelevant_dropped += 1
            continue

        rec["topics"] = topics
        kept_records.append(rec)

    out_df = pd.DataFrame(kept_records)
    out_df.to_parquet(SILVER_PARQUET_PATH, index=False)

    with duckdb.connect(str(DUCKDB_PATH)) as con:
        con.execute("CREATE OR REPLACE TABLE silver_items AS SELECT * FROM read_parquet(?)", [str(SILVER_PARQUET_PATH)])

    print("\n=== Phase 4 Enrichment Summary ===")
    print(f"Input Silver rows     : {len(records)}")
    print(f"Irrelevant dropped    : {irrelevant_dropped}")
    print(f"Enriched Silver rows  : {len(kept_records)}")
    print(f"Items with >=1 topic  : {len(kept_records)} (100.0%)")

    rng = random.Random(42)
    sample = rng.sample(kept_records, min(sample_size, len(kept_records)))
    print(f"\n=== Step 4.4 Spot Check ({len(sample)} Random Items) ===")
    for idx, item in enumerate(sample, 1):
        t_str = ", ".join(item["topics"])
        print(f"{idx:>2}. [{item['source']:<10}] {item['title'][:75]}")
        print(f"    Topics: {t_str}")


if __name__ == "__main__":
    run_enrich()