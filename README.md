# NYC Taxi Analytics Platform

A chat-driven analytics app for exploring NYC Yellow Taxi trip data (Sep–Nov 2025). Ask questions in plain English, get interactive charts — powered by a local LLM, AWS Glue ETL, and PostgreSQL.

---

## Architecture

```
User → Streamlit Chat UI (http://localhost:8501)
              ↓
        FastAPI/Streamlit Backend
              ↓                ↓
    Ollama LLM (SQLCoder)   PostgreSQL
    Text-to-SQL generation  Gold layer data
              ↑
     infra/load_to_postgres.py
              ↑
    AWS S3 Gold Parquet (via AWS Glue ETL)
```

**Data pipeline (Medallion architecture):**

```
Raw Parquet (S3 Bronze)
      ↓  [silver Glue job — clean + feature engineer]
Partitioned Parquet (S3 Silver)
      ↓  [gold Glue job — aggregate into 3 marts]
Analytics Parquet (S3 Gold)
      ↓  [infra/load_to_postgres.py — one-time load]
PostgreSQL (local)
      ↓  [Streamlit + SQLCoder]
Interactive Charts
```

---

## Features

- **Natural language queries** — type a question, get a chart
- **Local LLM only** — `sqlcoder:7b` via Ollama; no data leaves your machine
- **Self-correcting SQL** — if generated SQL fails, the LLM auto-retries with the error
- **Smart chart selection** — time series, bar, KPI indicator, or table chosen automatically
- **Canned queries** — 6 sidebar example questions always produce correct SQL
- ~9 million trips across Sep, Oct, Nov 2025

---

## Gold Layer Tables (PostgreSQL)

| Table | Description | Key Columns |
|-------|-------------|-------------|
| `agg_daily_kpis` | Daily executive KPIs | `trip_date`, `total_trips`, `total_revenue`, `avg_fare`, `avg_trip_distance` |
| `dim_date` | Date dimension | `date`, `year`, `month`, `day_of_week` |
| `agg_hourly_demand` | Hourly pickup demand | `trip_date`, `pickup_hour`, `total_trips`, `avg_trip_duration` |
| `agg_vendor_daily` | Per-vendor daily stats | `trip_date`, `vendor_id`, `total_trips`, `total_revenue`, `avg_fare` |
| `agg_zone_demand` | Per-zone pickup demand | `trip_date`, `pulocationid`, `total_trips`, `total_revenue` |

> Vendor IDs: `1` = Creative Mobile Technologies, `2` = VeriFone Inc.

---

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Python | 3.11+ | Backend |
| Docker Desktop | Any | PostgreSQL container |
| [Ollama](https://ollama.com) | Latest | Local LLM runtime |
| AWS credentials | — | S3 access for initial data load |

---

## Setup

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd NYC_Taxi_AWS_Project
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp backend/.env.example .env   # or create .env in the project root
```

Edit `.env`:

```env
# PostgreSQL (defaults match docker-compose.yml)
POSTGRES_HOST=localhost
POSTGRES_PORT=5433
POSTGRES_USER=taxi
POSTGRES_PASSWORD=taxi123
POSTGRES_DB=nyc_taxi

# Ollama
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=sqlcoder:7b
OLLAMA_TIMEOUT=120

# AWS — needed only for infra/load_to_postgres.py
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
AWS_REGION=us-east-1
S3_GOLD_BUCKET=your-bucket-name
S3_GOLD_PREFIX=gold
```

### 3. Start PostgreSQL

```bash
docker compose up -d
```

PostgreSQL will be available on port **5433** (avoids conflicts with any local Postgres on 5432).

### 4. Load Gold data from S3

> One-time operation. Requires AWS credentials in `.env` and the Gold layer already written to S3 by the Glue jobs.

```bash
python infra/load_to_postgres.py
```

Expected output:
```
NYC Taxi — S3 Gold → PostgreSQL Loader
Bucket : s3://<your-bucket>/gold/

  [agg_daily_kpis] reading s3://... 92 rows
  [agg_daily_kpis] writing 92 rows to postgres ... done
  ...

Row counts (verification):
  agg_daily_kpis: 92 rows
  agg_hourly_demand: 2,208 rows
  ...
Done! Database is ready.
```

### 5. Pull the LLM model

```bash
ollama pull sqlcoder:7b
```

### 6. Launch the app

```bash
streamlit run app/main.py
```

Open [http://localhost:8501](http://localhost:8501).

---

## Usage

Type any question about NYC taxi data in the chat box, or click a sidebar example:

- "Total trips per day in September"
- "Which hour has the most pickups?"
- "Compare revenue: vendor 1 vs vendor 2"
- "Top 10 busiest pickup zones"
- "Average fare by day of week"
- "Daily revenue trend in October"

The app will:
1. Pass your question to `sqlcoder:7b` → generates SQL
2. Execute the SQL against PostgreSQL
3. Automatically pick the best chart type (line, bar, KPI, table)
4. Show the generated SQL in an expandable panel

---

## Project Structure

```
NYC_Taxi_AWS_Project/
├── app/
│   ├── main.py                  # Streamlit entry point
│   ├── config.py                # Settings (pydantic-settings + .env)
│   ├── services/
│   │   ├── llm.py               # Ollama client, SQL extraction, sanitization
│   │   └── db.py                # SQLAlchemy query execution
│   ├── viz/
│   │   └── advisor.py           # Auto chart selection (Plotly)
│   └── prompts/
│       └── sql_generation.py    # LLM prompt templates + canned queries
├── infra/
│   └── load_to_postgres.py      # S3 Gold → PostgreSQL one-time loader
├── glue_jobs/                   # AWS Glue PySpark ETL jobs (READ-ONLY)
│   ├── nyc_taxi_silver_glue_job.py
│   ├── nyc_taxi_gold_glue_job.py
│   └── transformations.py
├── src/                         # Legacy ETL — DO NOT MODIFY (runs in AWS)
├── tests/                       # pytest test suite
├── docs/
│   └── superpowers/plans/       # Implementation plans
├── docker-compose.yml           # PostgreSQL container
├── requirements.txt
└── .env                         # Local config (not committed)
```

---

## Running Tests

```bash
pytest tests/ -v
```

---

## AWS Glue ETL (reference — do not modify)

The `glue_jobs/` and `src/` directories contain PySpark jobs that run in AWS:

| Job | Input | Output |
|-----|-------|--------|
| Silver | S3 Bronze raw Parquet | S3 Silver cleaned + partitioned Parquet |
| Gold | S3 Silver | S3 Gold — 3 analytics marts (executive, operations, geography) |

**Do not edit these files.** They are deployed to and run in AWS Glue production.

---

## AWS Configuration (reference)

| Setting | Value |
|---------|-------|
| Region | `us-east-1` |
| Athena Workgroup | `nyc-taxi-analytics` |
| Athena DB | `nyc_taxi_gold` |
| S3 Gold Path | `s3://<bucket>/gold/` |
| Athena Results | `s3://<bucket>/athena-results/` |

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Chat UI | Streamlit |
| Charts | Plotly Express |
| Text-to-SQL | Ollama + `sqlcoder:7b` |
| Database | PostgreSQL 16 (Docker) |
| ORM/Query | SQLAlchemy 2.0 |
| ETL | AWS Glue PySpark |
| Storage | AWS S3 (Parquet + Snappy) |
| Config | pydantic-settings + `.env` |
