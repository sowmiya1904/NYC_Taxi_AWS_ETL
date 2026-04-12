# NYC Taxi Text-to-SQL Analytics Platform

## Project Overview
Chat-driven analytics app. Users ask natural language questions → local LLM converts to SQL →
AWS Athena queries Gold layer S3 parquet → interactive charts rendered in React.

## Architecture
```
User → React Chat UI (http://localhost:5173)
           ↓
      FastAPI Backend (http://localhost:8000)
           ↓              ↓
  Ollama LLM         AWS Athena
  (SQLCoder)    (queries S3 Gold Parquet)
```

## Repo Structure
- `backend/` — FastAPI Python app (Text-to-SQL, Athena, viz logic)
- `frontend/` — React TypeScript SPA (chat UI, charts)
- `src/` — Existing AWS Glue ETL jobs (**DO NOT MODIFY** — these run in AWS)
- `infra/` — Athena setup scripts and IaC
- `docs/superpowers/plans/` — Implementation plans
- `glue_jobs/`, `src/` — Legacy ETL code (read-only reference)

## Medallion Architecture (ETL — already built)
| Stage | Path | Purpose |
|-------|------|---------|
| Bronze | S3 raw parquet | Ingestion only |
| Silver | S3 partitioned parquet | Cleaned + feature engineered |
| Gold | S3 partitioned parquet (3 marts) | Analytics-ready aggregations |

## Gold Layer Data Marts (Athena tables in `nyc_taxi_gold` DB)
| Table | Key Columns | Partition |
|-------|-------------|-----------|
| `mart_executive.agg_daily_kpis` | trip_date, total_trips, total_revenue, avg_fare, avg_trip_distance | trip_date |
| `mart_executive.dim_date` | date, year, month, day_of_week | year |
| `mart_executive.fact_taxi_trips` | pickup_ts, dropoff_ts, fare_amount, trip_distance, vendor_id, pulocationid, dolocationid, pickup_hour, trip_duration_min | year, month |
| `mart_operations.agg_hourly_demand` | trip_date, pickup_hour, total_trips, avg_trip_duration | trip_date |
| `mart_operations.agg_vendor_daily` | trip_date, vendor_id, total_trips, total_revenue, avg_fare | trip_date |
| `mart_geography.agg_zone_demand` | trip_date, pulocationid, total_trips, total_revenue | trip_date |

Data covers: **September 2025 to November 2025**

## Local LLM Setup (Ollama)
- **URL**: http://localhost:11434
- **Primary model**: `sqlcoder:7b` — purpose-built for Text-to-SQL
- **Fallback model**: `llama3.1:8b` — better reasoning for ambiguous questions
- **Install**: `ollama pull sqlcoder:7b`
- **Temperature**: 0.1 (deterministic SQL output)

## AWS Configuration
- Region: `us-east-1`
- Athena Workgroup: `nyc-taxi-analytics`
- Athena DB: `nyc_taxi_gold`
- S3 Gold Path: `s3://<your-bucket>/gold/`
- Athena Results: `s3://<your-bucket>/athena-results/`
- Config file: `backend/.env` (copy from `backend/.env.example`)

## Dev Commands
```bash
# Install Ollama model
ollama pull sqlcoder:7b

# Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev            # http://localhost:5173

# Tests
cd backend && pytest tests/ -v
cd frontend && npx playwright test

# Athena setup (run once)
python infra/athena_setup.py --bucket your-bucket-name
```

## Claude Code Skills to Use
| Situation | Skill |
|-----------|-------|
| Planning new features | `/superpowers:writing-plans` |
| Before building anything new | `/superpowers:brainstorming` |
| Building UI components | `/frontend-design:frontend-design` |
| Debugging bugs/test failures | `/superpowers:systematic-debugging` |
| E2E browser testing | Use `playwright` MCP tools |
| Profiling Athena tables | `/data-engineering:profiling-tables` |
| Querying data for analysis | `/data-engineering:analyzing-data` |
| Before claiming work complete | `/superpowers:verification-before-completion` |
| Code review | `/superpowers:requesting-code-review` |

## Important Rules
1. **NEVER modify `src/` Glue jobs** — they run in AWS production
2. **All SQL must be Athena/Presto compatible** — no MySQL/Postgres syntax
3. **Always use `trip_date` partitions in WHERE clauses** — reduces Athena cost
4. **Local LLM only for SQL generation** — never send raw user data to external APIs
5. **SQL is read-only** — only SELECT queries; reject DDL/DML in the validator
6. **Table names must use full schema prefix**: `mart_executive.agg_daily_kpis` not `agg_daily_kpis`

## Column Naming Notes
- Glue jobs normalize all column names to **lowercase**
- Gold job uses `_ts` suffix for timestamps (`pickup_ts`, `dropoff_ts`)
- Partition columns derived by Gold job: `year`, `month` from `pickup_ts`
- `vendor_id`: 1 = Creative Mobile Technologies, 2 = VeriFone Inc.
