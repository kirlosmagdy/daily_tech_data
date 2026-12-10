# Data Sources & Extraction Specification

All connectors live in `connectors/` and follow the contract in `docs/CONNECTOR_CONTRACT.md`.

| Source | Endpoint / Method | Key Parameters | Rate Limit / Timeout | Trust Tier (Weight) | Min Score |
|---|---|---|---|---|---|
| **daily.dev** | Public API (`/feeds/popular`, `/feeds/tag/{tag}`) | 1 popular + up to 3 tag feeds; `page_size=25`; Bearer token | Max 4 requests/run; 20s timeout; 200 requests/month free quota | Tier 3 (`0.6`) | `0` upvotes |
| **Medium** | RSS feeds of publications in `config.yaml` | `lookback_hours=168` (7-day look-back) | Per-feed 20s timeout, `0.5s` inter-feed delay | Tier 3 (`0.6`) | `0` |
| **DevBytes** | HTML pages under `/news` | `max_pages=40`; `lookback_hours=168` (7-day look-back) | `delay_seconds=1.0` between pages | Tier 3 (`0.6`) | `0` |
| **Reddit** | Arctic Shift archive | 25 newest posts per subreddit; `lookback_hours=72` | Per-subreddit request | Tier 3 (`0.6`) | `10` |