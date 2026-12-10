# Connector Contract

Every source module in `connectors/` must expose a single entry-point function with the following signature:

```python
def extract(cfg: dict) -> dict:
```

## Return Dictionary Schema


| Key | Type | Description |
|---|---|---|
| `source` | `str` | Canonical source identifier (e.g., `"medium"`, `"reddit"`). |
| `status` | `str` | Execution outcome (see Status Values below). |
| `count` | `int` | Number of raw items returned in `items` (`len(items)`). |
| `duration_s` | `float` | Wall-clock execution time in seconds, rounded to 2 decimals. |
| `error` | `str \| None` | Error summary when `status` is not `"ok"`, otherwise `None`. |
| `collected_at` | `str` | ISO-8601 UTC timestamp when extraction completed. |
| `items` | `list[dict]` | List of source-specific raw item dictionaries. |

## Status Values

* **`ok`**: All requests for the source succeeded without errors.
* **`partial`**: Some sub-requests failed, but at least one item was returned.
* **`degraded`**: A sub-request hit a hard limit (HTTP 403/429) or a required token was missing; items may be partial or empty.
* **`failed`**: The source raised an error and returned no items.

> `skipped` is reserved for future use; the current connectors do not return it.