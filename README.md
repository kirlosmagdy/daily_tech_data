<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:f5b700,100:0b0b0d&height=220&section=header&text=Daily%20Tech%20%26%20Data%20Pulse&fontSize=46&fontColor=ffffff&fontAlignY=38&desc=An%20automated%20data%20engineering%20pipeline%20%C2%B7%20%240%20to%20run&descSize=18&descAlignY=58" alt="Daily Tech & Data Pulse" width="100%"/>

### One feed for data engineering, AI and cloud, collected, cleaned, ranked and published automatically every morning.

<br/>

[![Open the live site](https://img.shields.io/badge/%E2%96%B6%20OPEN%20THE%20LIVE%20SITE-daily--tech--data.vercel.app-f5b700?style=for-the-badge&logo=vercel&logoColor=black)](https://daily-tech-data.vercel.app)

<br/>

[![Daily pipeline](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/daily_data.yml/badge.svg)](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/daily_data.yml)
[![CI tests](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/ci_tests.yml/badge.svg)](https://github.com/kirlosmagdy/daily_tech_data/actions/workflows/ci_tests.yml)
![Python](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-DuckDB-FF694B?logo=dbt&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=nextdotjs&logoColor=white)
![Hosting cost](https://img.shields.io/badge/hosting%20cost-%240-2ea44f)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

</div>

---

## At a glance

| | |
|---|---|
| **Sources** | daily.dev · Medium publications · DevBytes · Reddit |
| **Runs** | every day at 10:55 Cairo time, fully automatic |
| **Output** | a ranked 7-day feed on a static website + a Telegram digest of what is new |
| **Topics** | Data Engineering · Analytics & BI · Databases & Warehouses · AI & ML · Dev & Tools · Cloud · Security · Open Source |
| **Stack** | Python · pandas · DuckDB · dbt · Parquet · Next.js · GitHub Actions · Vercel |
| **Quality** | 49 unit tests, dbt data tests on every run, CI on every push |
| **Cost** | **$0** (free tiers only, no server, no database to host) |

## What it does

Following data engineering, AI and cloud usually means opening a dozen tabs. This project does it once a day and shows the result in one place:

1. **Collects** fresh posts from four sources with polite, rate-limited connectors.
2. **Cleans** them: HTML stripped, tracking parameters removed from URLs, English only, duplicates merged across sources, noise filtered out.
3. **Tags** each item with topics and drops what is off-topic.
4. **Ranks** them by engagement, source trust, freshness and cross-source mentions.
5. **Publishes** a static website and sends a **Telegram digest** with only the items that are new.

Every card shows its **real origin** (X, Reddit, Medium, DevBytes or Web). When daily.dev surfaces a post that lives on another site, the card says `via daily.dev`.

<!-- Add a screenshot of the site as docs/screenshot.png and uncomment the next line:
![Screenshot of the site](docs/screenshot.png)
-->

**The Telegram digest looks like this:**

```
Daily Tech & Data Pulse (2026-12-12) — 34 new
• medium: ok (32)
• daily_dev: degraded (0)
• devbytes: ok (40)
• reddit: ok (19)

Newest items:
• [Medium] Monolith vs Microservices: What Production Experience Teaches Us
• [Reddit] Why Data Engineers shouldn't ignore Azure VNets & Private Endpoints
• [Medium] Vibe Coding Without Burning Down Kubernetes: ...
```

The per-source status line is deliberate: the pipeline reports its own health instead of hiding problems.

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
| **Bronze** | Connectors write raw JSON plus a run report. One failing source never stops the others; the run stops only if *every* source returns nothing. | `connectors/`, `pipeline/extract.py` |
| **Silver** | HTML stripping, canonical URLs, English-only filter, cross-source de-duplication, title and snippet cleaning, quality filters, 90-day rolling Parquet history. | `pipeline/normalize.py`, `pipeline/enrich.py` |
| **Gold** | dbt models on an ephemeral DuckDB: ranking and the 7-day feed, guarded by schema and freshness tests. | `dbt_project/` |
| **Serve** | Three compact JSON files feed a static Next.js site. The Telegram digest lists only items that were not in the history before the run. | `pipeline/export.py`, `site/`, `pipeline/notify.py` |

## Sources

| Source | How it is read | Quality rules |
|---|---|---|
| **daily.dev** | Public API: the popular feed and tag feeds (`data-engineering`, `ai`, `python`), at most 3 requests per run | Drops retweets, YouTube links and near-duplicate titles |
| **Medium** | RSS feeds of selected publications: Data Engineer Things, Airbnb Engineering, Netflix TechBlog, ITNEXT, Towards AI | 7-day look-back, boilerplate removed from snippets |
| **DevBytes** | Walks the `/news` pages back through the last 7 days | One unique article URL per item |
| **Reddit** | Public Arctic Shift archive of `r/dataengineering`, `r/MachineLearning`, `r/datascience` | Only posts with at least 10 votes that match a topic |

## How ranking works

```
rank_score = engagement_percentile × trust_weight × freshness × cross_source_bonus
```

- **Engagement percentile:** where the post sits among the posts of its own source in the last 7 days (comments count double). Sources without engagement data (Medium, DevBytes) get a neutral 0.7.
- **Trust weight:** by source tier (1.0, 0.8 or 0.6).
- **Freshness:** halves every 18 hours.
- **Cross-source bonus:** +0.15 for every additional source that mentions the same URL, up to +0.45.

The site shows the last 7 days with **at most 15 items per origin per day**, either **newest first** (grouped by day) or **top ranked**. It also has search, origin filters, topic filters, a health dot per source, and a warning when the data is older than 36 hours. The theme follows your device (dark with a gold accent, or light).

## Engineering challenges solved

- **An unreliable scheduler.** GitHub's built-in cron started runs up to 9 hours late. The run is now started by a free external scheduler (cron-job.org) that calls the GitHub API at exactly 10:55 Cairo time.
- **Sites that block datacenter IPs.** Reddit and X reject requests from GitHub's servers. Reddit is read from a public archive, X posts arrive only through daily.dev, and nothing tries to hide that the code is a program.
- **A tight API budget.** The free daily.dev plan allows 200 requests per 30 days. The connector has a hard request cap, logs the remaining quota, and turns a `429` into a clear `degraded` status instead of a crash.
- **Noisy aggregators.** Retweets, videos, near-duplicate titles, "Continue reading…" boilerplate and Markdown leftovers are removed, and per-origin daily caps stop one source from burying the others.
- **Failure isolation.** A connector that crashes or returns an incomplete result only turns *its own* source `failed`; the other sources keep running. This is covered by tests.
- **No silent data loss.** If the history file cannot be read, it is backed up and the run fails loudly instead of starting from an empty history.

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.11 |
| Transform | pandas, DuckDB, dbt-duckdb |
| Storage | Parquet (90-day rolling history, committed to the repo) |
| Frontend | Next.js 14 static export, plain CSS |
| Automation | GitHub Actions, cron-job.org trigger, Vercel deploy hook |
| Notifications | Telegram Bot API |
| Quality | pytest, dbt tests, GitHub Actions CI |

## Project structure

```
daily_tech_data/
├── .github/workflows/   daily_data.yml (the pipeline run) and ci_tests.yml (tests on every push)
├── connectors/          daily_dev, medium, devbytes, reddit_archive + shared helpers
├── pipeline/            extract, normalize, enrich, export, notify, run
├── dbt_project/         staging view, gold_ranked_items, gold_today_feed + tests
├── seeds/topics.csv     topic keywords (8 topics)
├── data/history/        silver_items.parquet (90-day history)
├── site/                Next.js app and the exported JSON in site/data/
├── tests/               unit tests and fixtures
├── docs/                source specification and connector contract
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
dbt build --project-dir dbt_project --profiles-dir dbt_project   # models and data tests only

cd site && npm install && npm run dev                            # open the site locally
```

Create a `.env` file in the project root for local runs (every value is optional; a missing token just skips that part):

```
DAILY_DEV_TOKEN=...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```

> **Heads-up:** the free daily.dev plan allows **200 API requests per 30 days**, shared by every token and tool that acts as your account. One full run uses up to 3. Avoid running the whole pipeline many times with a real token; `python -m pipeline.run --skip-extract` reuses the raw files from the last extraction.

## Automation

1. **cron-job.org** calls the GitHub API every day at 10:55 Cairo time.
2. The **Daily Tech Data Pipeline** workflow runs the whole pipeline, commits the Parquet history and the three JSON files, and triggers a Vercel rebuild.
3. A **Telegram message** lists the new items (`[Medium] title`, `[Web] title (via daily.dev)`, ...). If the run fails, a short failure alert is sent instead.

Secrets used by the workflow:

| Secret | Purpose |
|---|---|
| `DAILY_DEV_TOKEN` | daily.dev API token |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Telegram digest and failure alert |
| `VERCEL_DEPLOY_HOOK_URL` | rebuilds the site after new data is committed |

The GitHub token that cron-job.org uses is separate and expires after one year; create a new one and replace it in the request header on cron-job.org when that happens.

## Limitations

- Reddit comes from the volunteer-run **Arctic Shift** archive; it can lag, return errors or disappear. Only posts with at least 10 votes that match the topics are shown.
- X is not collected directly (X blocks automated access). Only tweets that daily.dev surfaces appear, as opinions and exactly as published, never as verified news.
- Summaries on daily.dev items are generated by daily.dev and can be wrong.
- DevBytes rewrites news from other outlets and does not link to the original.
- The time on daily.dev items is when daily.dev added them, which is not always when the author published.
- The free daily.dev quota (200 requests per 30 days) limits how often the pipeline can run.

## Ideas for next steps

- Cap the number of posts per Medium publication per day so no single publication dominates.
- Drop posts from individual Medium authors unless they have real engagement.
- A weekly digest in addition to the daily one.
- More sources, such as Hacker News or Lobsters, behind the same connector contract (see `docs/CONNECTOR_CONTRACT.md`).

## License

MIT, see [LICENSE](LICENSE).

---

<div align="center">

Built by **Kirolos Magdy**, Data Engineer based in Alexandria, Egypt.
Open to Data Engineer and Analytics Engineer opportunities.

[GitHub](https://github.com/kirlosmagdy) · [LinkedIn](https://www.linkedin.com/in/kirolos-magdy1/) · [Live site](https://daily-tech-data.vercel.app)

If this project helped or inspired you, a ⭐ on the repo is appreciated.

</div>
