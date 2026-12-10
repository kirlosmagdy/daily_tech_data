<div align="center">

<img src="docs/banner.svg" alt="Daily Tech & Data Pulse" width="100%"/>

<br/>

[![Live site](https://img.shields.io/badge/live%20site-daily--tech--data.vercel.app-f5b700?style=for-the-badge&logo=vercel&logoColor=black)](https://daily-tech-data.vercel.app)

[![Daily pipeline](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/daily_data.yml/badge.svg)](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/daily_data.yml)
[![CI tests](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/ci_tests.yml/badge.svg)](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/ci_tests.yml)
![Python](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-DuckDB-FF694B?logo=dbt&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=nextdotjs&logoColor=white)
![Cost](https://img.shields.io/badge/hosting%20cost-%240-2ea44f)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**An end-to-end data engineering project: it collects, cleans, ranks and publishes the best of data engineering, AI and cloud content, automatically, every morning.**

</div>

---

## What it does

Every day at **10:55 Cairo time** a pipeline pulls fresh posts from four sources, removes duplicates and noise, tags topics, ranks everything, publishes a static website, and sends a **Telegram digest** of what is new. No server, no database to host, no paid service.

- **One feed, four sources:** daily.dev, Medium publications, DevBytes and Reddit.
- **Real origin on every card:** a post that daily.dev surfaces from X, Reddit or Medium is labelled with its true origin and shown as `via daily.dev`.
- **Ranked, not just sorted:** engagement, source trust, freshness and cross-source mentions decide what comes first.
- **Honest about its own health:** every source shows a status dot; if the data is older than 36 hours the site says so.
- **Free to run:** GitHub Actions + Vercel free tiers, Parquet history stored in the repo.

## Architecture

```mermaid
flowchart LR
    A["cron-job.org<br/>10:55 Cairo"] -->|"workflow_dispatch"| B["GitHub Actions"]
    B --> C["Extract<br/>daily.dev, Medium,<br/>DevBytes, Reddit"]
    C --> D["Normalize<br/>clean, dedupe, filter"]
    D --> E["Enrich<br/>topic tagging"]
    E --> F["dbt + DuckDB<br/>rank and 7-day feed"]
    F --> G["Export<br/>3 small JSON files"]
    G --> H[("Git commit<br/>Parquet history + JSON")]
    H --> I["Vercel<br/>Next.js static site"]
    H --> J["Telegram<br/>daily digest"]
```

| Layer | What happens | Where |
|---|---|---|
| **Bronze** | Polite, rate-limited connectors write raw JSON plus a run report. One failing source never stops the others; the run stops only if *every* source fails. | `connectors/`, `pipeline/extract.py` |
| **Silver** | HTML stripping, canonical URLs (tracking parameters removed), English-only filter, cross-source de-duplication, title and snippet cleaning, quality filters, 90-day rolling Parquet history. | `pipeline/normalize.py`, `pipeline/enrich.py` |
| **Gold** | dbt models on an ephemeral DuckDB: ranking and the 7-day feed, with schema and freshness tests. | `dbt_project/` |
| **Serve** | Three compact JSON files feed a static Next.js site; the Telegram digest lists only items that were not in the history before the run. | `pipeline/export.py`, `site/`, `pipeline/notify.py` |

## Sources

| Source | How it is read | Quality rules |
|---|---|---|
| **daily.dev** | Public API: popular feed + tag feeds (`data-engineering`, `ai`, `python`), at most 4 requests per run | Drops retweets, YouTube links and near-duplicate titles |
| **Medium** | RSS feeds of selected publications (Data Engineer Things, Airbnb Engineering, Netflix TechBlog, ITNEXT, Towards AI) | 7-day look-back, boilerplate removed from snippets |
| **DevBytes** | Walks the `/news` pages back through the last 7 days | One unique article URL per item |
| **Reddit** | Public Arctic Shift archive of `r/dataengineering`, `r/MachineLearning`, `r/datascience` | Only posts with at least 10 votes that match a topic |

Items that arrive through daily.dev from X are shown with an **X** badge and the text `via daily.dev`.

## How ranking works

```
rank_score = engagement_percentile x trust_weight x freshness x cross_source_bonus
```

- **Engagement percentile:** where the post sits among its source's posts of the last 7 days (comments count double). Sources without engagement data (Medium, DevBytes) get a neutral 0.7.
- **Trust weight:** by source tier (tier 1 = 1.0, tier 2 = 0.8, tier 3 = 0.6).
- **Freshness:** halves every 18 hours.
- **Cross-source bonus:** +0.15 for every additional source that mentions the same URL, up to +0.45.

The site shows the last 7 days, at most **15 items per origin per day**, either **newest first** (grouped by day) or **top ranked**.

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.11 |
| Transform | pandas, DuckDB, dbt-duckdb |
| Storage | Parquet (90-day rolling history, committed to the repo) |
| Frontend | Next.js 14 static export, plain CSS (dark and light theme) |
| Automation | GitHub Actions, cron-job.org trigger, Vercel deploy hook |
| Notifications | Telegram Bot API |
| Quality | pytest, dbt tests, GitHub Actions CI |

## Project structure

```
daily_tech_data/
├── .github/workflows/   daily_data.yml (pipeline run) and ci_tests.yml (tests on every push)
├── connectors/          daily_dev, medium, devbytes, reddit_archive + shared helpers
├── pipeline/            extract, normalize, enrich, export, notify, run
├── dbt_project/         staging view, gold_ranked_items, gold_today_feed + tests
├── seeds/topics.csv     topic keywords (8 topics)
├── data/history/        silver_items.parquet (90-day history)
├── site/                Next.js app and the exported JSON in site/data/
├── tests/               unit tests and fixtures
├── docs/                banner, source specification, connector contract
└── config.yaml          sources, thresholds, origins, limits
```

## Run it locally

```bash
git clone https://github.com/kirlosmagdy/daily_tech_data.git
cd daily_tech_data

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

pytest                             # unit tests
python -m pipeline.run             # extract -> normalize -> enrich -> dbt -> export
dbt build --project-dir dbt_project --profiles-dir dbt_project   # models + data tests only

cd site && npm install && npm run dev                            # open the site locally
```

Create a `.env` file in the project root for local runs (all values are optional; a missing token just skips that part):

```
DAILY_DEV_TOKEN=...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```

> **Heads-up:** the free daily.dev plan allows **200 API requests per 30 days**, shared by every token and tool that acts as your account. One pipeline run uses up to 4, so avoid running the full pipeline locally many times with a real token (use `python -m pipeline.run --skip-extract` to reuse raw files).

## Automation

1. **cron-job.org** calls the GitHub API every day at 10:55 Cairo time (GitHub's own scheduler can start hours late, so it is not used).
2. The **Daily Tech Data Pipeline** workflow runs the whole pipeline, commits the Parquet history and the three JSON files, and triggers a Vercel rebuild.
3. A **Telegram message** lists the new items (`[Medium] title`, `[Web] title (via daily.dev)`, ...) and a short alert is sent if the run fails.

GitHub secrets used by the workflow:

| Secret | Purpose |
|---|---|
| `DAILY_DEV_TOKEN` | daily.dev API token |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Telegram digest and failure alert |
| `VERCEL_DEPLOY_HOOK_URL` | rebuilds the site after new data is committed |

The GitHub token that cron-job.org uses is separate and expires after one year; create a new one and replace it in the request header on cron-job.org when it does.

## Design decisions

- **Failure isolation:** every connector returns a status (`ok`, `partial`, `degraded`, `failed`); the site and the Telegram message show them instead of hiding problems.
- **No silent data loss:** if the history file cannot be read, it is backed up and the run fails loudly instead of starting from an empty history.
- **Idempotent and cheap:** DuckDB is rebuilt from Parquet on every run; only three small JSON files change on the site side.
- **Polite scraping:** custom User-Agent, delays between requests, hard request caps, and a source stops as soon as it answers 403 or 429.
- **Tested:** unit tests cover the normalization rules, export caps and origin detection, Telegram formatting, the DevBytes parser and the Reddit connector (mocked HTTP), plus dbt data tests on every run.

## Limitations

- Reddit comes from the volunteer-run **Arctic Shift** archive; it can lag, return errors or disappear. Only posts with at least 10 votes that match the topics are shown.
- X is not collected directly (X blocks automated access). Only tweets that daily.dev surfaces appear, as opinions and exactly as published, not as verified news.
- Summaries on daily.dev items are generated by daily.dev and can be wrong.
- DevBytes rewrites news from other outlets and does not link to the original.
- The time on daily.dev items is when daily.dev added them, which is not always when the author published.
- The free daily.dev quota (200 requests per 30 days) limits how often the pipeline can run.

## License

MIT, see [LICENSE](LICENSE).

---

<div align="center">

Built by **Kirolos Magdy**, Data Engineer, Alexandria, Egypt

[GitHub](https://github.com/kirlosmagdy) · [LinkedIn](https://www.linkedin.com/in/kirolos-magdy1/)

If you find this useful, a star on the repo is appreciated.

</div>
