# Daily Tech & Data Pulse

**Live Site:** [https://daily-tech-data.vercel.app](https://daily-tech-data.vercel.app)

An end-to-end automated data engineering pipeline and static analytics platform that extracts, deduplicates, enriches, ranks, and publishes technical and data engineering content daily at **$0 hosting cost**.

<!-- Screenshot placeholder: add docs/screenshot.png and uncomment the line below -->
<!-- ![Site Screenshot](docs/screenshot.png) -->

## Architecture (Medallion Pipeline)

- **Bronze Layer** (`connectors/`, `pipeline/extract.py`): Polite, rate-limited connectors for the active sources (`daily_dev`, `medium`, `devbytes`, `reddit`) writing raw daily JSON batches and `_run_report.json` to `data/raw/YYYY-MM-DD/`.
- **Silver Layer** (`pipeline/normalize.py`, `pipeline/enrich.py`): HTML stripping, English language filtering, canonical URL normalization, cross-source deduplication, seed-driven topic/tool regex tagging, VADER sentiment scoring, and 90-day rolling Parquet persistence (`data/history/silver_items.parquet`).
- **Gold Layer** (`dbt_project/`): Ephemeral DuckDB rebuild executing 1 staging view, Gold analytical models, and schema/freshness tests via `dbt build`.
- **Static Export & Frontend** (`pipeline/export.py`, `site/`): Compact JSON feeds exported to `site/data/` powering a static Next.js application deployed on Vercel.

## Schedule

The pipeline runs every day at **10:55 Cairo time**, started by the free service **cron-job.org** through the GitHub API. If the GitHub token used there expires, create a new token and replace it in the `Authorization` header on cron-job.org.

## Sources

**Active on GitHub Actions:**

- **daily.dev** — data engineering / AI / Python aggregator
- **Medium publications** — Data Engineer Things, Airbnb Engineering, Netflix TechBlog, ITNEXT, Towards AI
- **DevBytes**
- **Reddit** — public Arctic Shift archive of Reddit posts (run by volunteers; it can lag or disappear; only posts with at least 10 votes that match the topics are shown).

**Disabled on GitHub:**

- **X** — Selenium connector; disabled on GitHub because X blocks datacenter IPs

Each item on the site shows its **real origin** (X, Reddit, Medium, DevBytes, Web) as a colored badge, with `via daily.dev` shown when the pipeline source differs from the article's true origin.

## Limitations

- Reddit relies on the volunteer-run Arctic Shift archive, which can lag or disappear; only posts with at least 10 votes that match the topics are shown.

## Required GitHub Secrets

Set these in **Settings → Secrets and variables → Actions**:

| Secret | Purpose |
|---|---|
| `DAILY_DEV_TOKEN` | daily.dev API token |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token |
| `TELEGRAM_CHAT_ID` | Telegram chat/channel ID |
| `VERCEL_DEPLOY_HOOK_URL` | Vercel deploy hook to trigger a frontend rebuild |

`GITHUB_TOKEN` is provided automatically by GitHub Actions and needs no setup.

## Telegram Notification

The pipeline sends one Telegram message per successful run using `[Origin] title` format (for example `[Medium] …`, `[Web] …`, `[X] …`). A short failure alert is sent if the workflow fails. The message is sent by `pipeline/notify.py` after the data commit. Missing credentials produce a warning and do not fail the run.

## Airflow Showcase

The `airflow/` folder contains an optional self-hosted Apache Airflow setup for local experimentation. It is **not** used by the daily GitHub Actions pipeline.

Contents:

- `airflow/docker-compose.yml` — Docker Compose definition for a local Airflow instance
- `airflow/Dockerfile` — custom Airflow image
- `airflow/dags/daily_tech_data_dag.py` — a single DAG entry point
- `airflow/.gitkeep` — placeholder file

To run: `cd airflow && docker compose up`. See the DAG file for task definitions.

## Local Quickstart

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Run unit tests
pytest -v

# 3. Run the full pipeline (Extract -> Normalize -> Enrich -> dbt build -> Export)
python -m pipeline.run

# 4. Run dbt models and data quality tests directly (optional)
dbt build --project-dir dbt_project --profiles-dir dbt_project

# 5. Build and run the static Next.js frontend
cd site
npm install
npm run build
npm run dev