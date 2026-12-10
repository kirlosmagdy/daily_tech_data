import os
from unittest.mock import MagicMock, patch

from connectors import daily_dev


def _mock_429():
    resp = MagicMock()
    resp.status_code = 429
    resp.headers = {"retry-after": "3600"}
    resp.json.return_value = {
        "error": "rate_limit_exceeded",
        "message": "Monthly quota reached",
    }
    resp.raise_for_status = MagicMock()
    return resp


def test_429_reports_monthly_quota():
    config = {"sources": {"daily_dev": {"tags": ["data-engineering"]}}}
    with patch.dict(os.environ, {"DAILY_DEV_TOKEN": "fake-token"}), patch(
        "connectors.daily_dev.requests.get", return_value=_mock_429()
    ):
        result = daily_dev.extract(config)

    assert result["status"] == "degraded"
    assert result["count"] == 0
    assert "Monthly quota reached" in result["error"]
    assert "retry-after: 3600s" in result["error"]