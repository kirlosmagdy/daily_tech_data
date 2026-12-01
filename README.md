# Daily Tech & Data Pulse

**Live Site:** [https://daily-tech-data.vercel.app](https://daily-tech-data.vercel.app)

An end-to-end automated data engineering pipeline and static analytics platform that extracts, deduplicates, enriches, ranks, and publishes technical and data engineering content daily at **$0 hosting cost**.

<!-- Add a screenshot of your site here if you have one! -->
<!-- ![Site Screenshot](docs/screenshot.png) -->

## Architecture (Medallion Pipeline)

- **Bronze Layer (`connectors/`, `pipeline/extract.py`):** Polite, rate-limited connectors for current active sources (`daily_dev`, `medium`, `devbytes`) writing raw daily JSON batches and `_run_report.json` to `data/raw/YYYY-MM-DD/`.
- **Silver Layer (`pipeline/normalize.py`, `pipeline/enrich.py`):** HTML stripping, English language filtering, canonical URL normalization, cross-source deduplication, seed-driven topic/tool regex tagging, VADER sentiment scoring, and 90-day rolling Parquet persistence (`data/history/silver_items.parquet`).
- **Gold Layer (`dbt_project/`):** Ephemeral DuckDB rebuild executing 1 staging view, Gold analytical models, and schema/freshness tests via `dbt build`.
- **Static Export & Frontend (`pipeline/export.py`, `site/`):** Compact JSON feeds exported to `site/data/` powering a static Next.js application deployed on Vercel.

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