"""T5: topic keyword cleanup — removed generics and regex renames."""
from pipeline.enrich import load_topics_seed, extract_topics_and_tools


def _match(title: str, snippet: str = "") -> list[str]:
    topic_rules = load_topics_seed()
    topics, _ = extract_topics_and_tools(title, snippet, [], topic_rules, [])
    return topics


def test_metrics_does_not_trigger_analytics():
    topics = _match("AI tools have gamed or hacked reward metrics")
    assert "analytics_and_bi" not in topics


def test_apache_spark_gets_data_engineering_not_open_source():
    topics = _match("Apache Spark UDFs")
    assert "data_engineering" in topics
    assert "open_source" not in topics