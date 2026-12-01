from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from connectors import daily_dev, devbytes, rss


def _base_cfg():
    return {
        "project": {"lookback_hours": 48, "max_snippet_length": 300},
        "sources": {
            "daily_dev": {
                "tags": ["t1", "t2", "t3", "t4", "t5"],
                "page_size": 25,
                "max_requests_per_run": 4,
            },
            "devbytes": {"max_pages": 10, "delay_seconds": 0.0},
        },
    }