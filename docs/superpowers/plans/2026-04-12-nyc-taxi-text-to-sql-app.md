# NYC Taxi Text-to-SQL LLM Web Application — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a chat-driven analytics web app where users ask natural language questions about NYC taxi data and receive interactive visualizations powered by a local LLM (Ollama + SQLCoder) querying AWS Athena over the existing Gold layer S3 data marts.

**Architecture:** FastAPI backend converts natural language → SQL via local LLM → executes on Athena over S3 Gold parquet → returns structured results → React frontend renders interactive charts and dashboard based on result shape.

**Tech Stack:** Python 3.11, FastAPI, Ollama (SQLCoder-7B or Llama3.1:8b), AWS Athena + Boto3, React 18, Recharts/Plotly, TailwindCSS, pytest, Playwright (E2E)

---

## Local LLM Recommendation

**Primary (Best for Text-to-SQL):** `ollama pull sqlcoder:7b`
- Defog SQLCoder — purpose-built for Text-to-SQL, near GPT-4 accuracy on SQL benchmarks
- Runs on 8GB VRAM / 16GB RAM (CPU-fallback available)

**Alternative (Better reasoning, slightly slower SQL):** `ollama pull llama3.1:8b`
- Great for explaining results and multi-turn context
- Better at understanding ambiguous questions

**High-quality option (if you have 32GB RAM):** `ollama pull deepseek-coder-v2:16b`

---

## File Structure

```
NYC_Taxi_AWS_Project/
├── CLAUDE.md                          # Updated with full project context
├── .claude/
│   └── settings.json                  # Hooks: lint, test, validate SQL
├── backend/
│   ├── main.py                        # FastAPI app entry point
│   ├── config.py                      # Settings (Athena DB, S3 bucket, Ollama URL)
│   ├── routers/
│   │   ├── chat.py                    # POST /chat/query endpoint
│   │   └── schema.py                  # GET /schema endpoint
│   ├── services/
│   │   ├── llm.py                     # Ollama client + SQL generation
│   │   ├── athena.py                  # Athena query execution + result fetch
│   │   └── viz_advisor.py             # Chart type suggestion from result shape
│   ├── prompts/
│   │   └── sql_generation.py          # System prompt + schema context for LLM
│   └── tests/
│       ├── test_llm.py
│       ├── test_athena.py
│       └── test_chat_router.py
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── ChatPanel.tsx          # Message thread + input
│   │   │   ├── ChartRenderer.tsx      # Dynamic chart based on viz_type
│   │   │   ├── DataTable.tsx          # Fallback table for raw results
│   │   │   └── QueryBadge.tsx         # Shows generated SQL
│   │   ├── hooks/
│   │   │   └── useChat.ts             # Chat state + API calls
│   │   └── types/
│   │       └── api.ts                 # TypeScript types for API responses
│   └── e2e/
│       └── chat.spec.ts               # Playwright E2E tests
└── infra/
    └── athena_setup.py                # Boto3 script to create Athena workgroup + DB
```

---

## Task 1: Project Bootstrap & Claude Code Configuration

**Files:**
- Modify: `CLAUDE.md`
- Create: `.claude/settings.json`
- Create: `backend/requirements.txt`
- Create: `frontend/package.json`

- [ ] **Step 1: Update CLAUDE.md with full project context**

Replace the existing CLAUDE.md with:

```markdown
# NYC Taxi Text-to-SQL Analytics Platform

## Project Overview
Chat-driven analytics app. Users ask natural language questions → local LLM converts to SQL → 
AWS Athena queries Gold layer S3 parquet → interactive charts rendered in React.

## Architecture
```
User → React Chat UI → FastAPI → Ollama (SQLCoder) → SQL
                              ↘ Athena → S3 Gold Parquet → JSON results → Charts
```

## Repo Structure
- `backend/` — FastAPI Python app
- `frontend/` — React TypeScript SPA
- `src/` — Existing AWS Glue ETL jobs (DO NOT MODIFY)
- `infra/` — IaC and Athena setup scripts
- `docs/` — Plans and documentation

## Gold Layer Data Marts (Athena tables in `nyc_taxi_gold` DB)
| Table | Key Columns | Partition |
|-------|-------------|-----------|
| mart_executive.agg_daily_kpis | trip_date, total_trips, total_revenue, avg_fare, avg_trip_distance | trip_date |
| mart_executive.dim_date | date, year, month, day_of_week | year |
| mart_executive.fact_taxi_trips | pickup_ts, dropoff_ts, fare_amount, trip_distance, vendor_id, pulocationid, dolocationid, pickup_hour, trip_duration_min | year, month |
| mart_operations.agg_hourly_demand | trip_date, pickup_hour, total_trips, avg_trip_duration | trip_date |
| mart_operations.agg_vendor_daily | trip_date, vendor_id, total_trips, total_revenue, avg_fare | trip_date |
| mart_geography.agg_zone_demand | trip_date, pulocationid, total_trips, total_revenue | trip_date |

## Local LLM
- Tool: Ollama (http://localhost:11434)
- Model: sqlcoder:7b (primary) or llama3.1:8b (fallback)
- Purpose: Natural language → SQL conversion only

## AWS Config
- Region: us-east-1 (update in backend/config.py)
- Athena Workgroup: nyc-taxi-analytics
- S3 Gold Path: s3://<your-bucket>/gold/
- Athena Results Bucket: s3://<your-bucket>/athena-results/

## Dev Commands
```bash
# Backend
cd backend && pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend
cd frontend && npm install
npm run dev  # http://localhost:5173

# Tests
cd backend && pytest tests/ -v
cd frontend && npx playwright test
```

## Important Rules
- NEVER modify files in `src/` (Glue jobs) — these run in AWS
- All SQL must be Athena-compatible (Presto SQL dialect)
- Local LLM only for SQL generation — never send PII to external APIs
- Use `trip_date` partitions in WHERE clauses for Athena cost efficiency
- Test all SQL against Athena before integrating
```

- [ ] **Step 2: Create .claude/settings.json with hooks**

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "cd /c/Users/sowmi/OneDrive/Projects/NYC_Taxi_AWS_Project && if [[ \"$CLAUDE_TOOL_INPUT_FILE_PATH\" == *backend*.py ]]; then python -m py_compile \"$CLAUDE_TOOL_INPUT_FILE_PATH\" 2>&1 && echo 'Syntax OK' || echo 'SYNTAX ERROR'; fi"
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "echo \"[Claude Code] Running: $CLAUDE_TOOL_INPUT_COMMAND\""
          }
        ]
      }
    ]
  },
  "permissions": {
    "allow": [
      "Bash(uvicorn:*)",
      "Bash(pytest:*)",
      "Bash(npm:*)",
      "Bash(pip:*)",
      "Bash(ollama:*)"
    ]
  }
}
```

- [ ] **Step 3: Create backend/requirements.txt**

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
boto3==1.35.0
pandas==2.2.0
httpx==0.27.0
pydantic==2.8.0
pydantic-settings==2.4.0
pytest==8.3.0
pytest-asyncio==0.23.0
httpx==0.27.0
```

- [ ] **Step 4: Install Ollama and pull SQLCoder**

```bash
# Windows: download from https://ollama.ai and install
# Then pull the model:
ollama pull sqlcoder:7b
# Verify:
ollama list
```

Expected output: `sqlcoder:7b` appears in the list.

- [ ] **Step 5: Commit bootstrap**

```bash
cd "/c/Users/sowmi/OneDrive/Projects/NYC_Taxi_AWS_Project"
git init  # if not already a git repo
git add CLAUDE.md .claude/settings.json backend/requirements.txt
git commit -m "feat: bootstrap Text-to-SQL app project structure"
```

---

## Task 2: Athena Infrastructure Setup

**Files:**
- Create: `infra/athena_setup.py`
- Create: `backend/config.py`

- [ ] **Step 1: Write the failing test for config loading**

```python
# backend/tests/test_config.py
import pytest
from backend.config import Settings

def test_settings_load():
    s = Settings()
    assert s.athena_database == "nyc_taxi_gold"
    assert s.athena_workgroup == "nyc-taxi-analytics"
    assert s.ollama_url == "http://localhost:11434"
    assert s.ollama_model == "sqlcoder:7b"
```

Run: `cd backend && pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.config'`

- [ ] **Step 2: Create backend/config.py**

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # AWS
    aws_region: str = "us-east-1"
    s3_gold_bucket: str = "your-nyc-taxi-bucket"
    s3_gold_prefix: str = "gold"
    athena_database: str = "nyc_taxi_gold"
    athena_workgroup: str = "nyc-taxi-analytics"
    athena_results_bucket: str = "s3://your-nyc-taxi-bucket/athena-results/"

    # Local LLM
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "sqlcoder:7b"
    ollama_timeout: int = 120

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
```

- [ ] **Step 3: Run test — expect PASS**

```bash
cd backend && pytest tests/test_config.py -v
```

Expected: `PASSED`

- [ ] **Step 4: Create infra/athena_setup.py**

```python
"""
Run once to set up Athena workgroup and external tables pointing to S3 Gold parquet.
Usage: python infra/athena_setup.py --bucket your-nyc-taxi-bucket
"""
import boto3
import argparse
import time

def create_workgroup(athena_client, workgroup: str, results_bucket: str):
    try:
        athena_client.create_work_group(
            Name=workgroup,
            Configuration={
                "ResultConfiguration": {
                    "OutputLocation": f"s3://{results_bucket}/athena-results/"
                },
                "EnforceWorkGroupConfiguration": True,
                "PublishCloudWatchMetricsEnabled": False,
            },
            Description="NYC Taxi Text-to-SQL analytics workgroup",
        )
        print(f"Created workgroup: {workgroup}")
    except athena_client.exceptions.InvalidRequestException:
        print(f"Workgroup {workgroup} already exists")

def run_query(athena_client, query: str, database: str, workgroup: str) -> str:
    response = athena_client.start_query_execution(
        QueryString=query,
        QueryExecutionContext={"Database": database},
        WorkGroup=workgroup,
    )
    exec_id = response["QueryExecutionId"]
    while True:
        result = athena_client.get_query_execution(QueryExecutionId=exec_id)
        state = result["QueryExecution"]["Status"]["State"]
        if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            break
        time.sleep(1)
    if state != "SUCCEEDED":
        reason = result["QueryExecution"]["Status"].get("StateChangeReason", "Unknown")
        raise RuntimeError(f"Query failed: {reason}")
    return exec_id

def setup_athena(bucket: str, region: str = "us-east-1"):
    athena = boto3.client("athena", region_name=region)
    glue = boto3.client("glue", region_name=region)
    workgroup = "nyc-taxi-analytics"
    database = "nyc_taxi_gold"
    gold_path = f"s3://{bucket}/gold"

    create_workgroup(athena, workgroup, bucket)

    # Create database
    run_query(athena, f"CREATE DATABASE IF NOT EXISTS {database}", "default", workgroup)
    print(f"Database ready: {database}")

    # The Gold Glue jobs already register tables in Glue Catalog.
    # Just verify they're accessible:
    tables = ["mart_executive/agg_daily_kpis", "mart_executive/dim_date",
              "mart_operations/agg_hourly_demand", "mart_operations/agg_vendor_daily",
              "mart_geography/agg_zone_demand"]
    print(f"Gold path: {gold_path}")
    print("Tables should be registered by Glue jobs. Verify in AWS Glue console.")
    print("Done! Update backend/.env with your bucket name.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bucket", required=True, help="S3 bucket name")
    parser.add_argument("--region", default="us-east-1")
    args = parser.parse_args()
    setup_athena(args.bucket, args.region)
```

- [ ] **Step 5: Commit**

```bash
git add backend/config.py backend/tests/test_config.py infra/athena_setup.py
git commit -m "feat: add config and Athena setup script"
```

---

## Task 3: Athena Query Service

**Files:**
- Create: `backend/services/athena.py`
- Create: `backend/tests/test_athena.py`

- [ ] **Step 1: Write failing tests for Athena service**

```python
# backend/tests/test_athena.py
import pytest
from unittest.mock import MagicMock, patch
from backend.services.athena import AthenaService

@pytest.fixture
def mock_athena_client():
    with patch("backend.services.athena.boto3.client") as mock:
        yield mock.return_value

def test_execute_query_returns_dataframe(mock_athena_client):
    # Arrange: mock start_query_execution
    mock_athena_client.start_query_execution.return_value = {
        "QueryExecutionId": "test-exec-id"
    }
    mock_athena_client.get_query_execution.return_value = {
        "QueryExecution": {"Status": {"State": "SUCCEEDED"}}
    }
    mock_athena_client.get_query_results.return_value = {
        "ResultSet": {
            "Rows": [
                {"Data": [{"VarCharValue": "trip_date"}, {"VarCharValue": "total_trips"}]},
                {"Data": [{"VarCharValue": "2025-09-01"}, {"VarCharValue": "45230"}]},
            ],
            "ResultSetMetadata": {
                "ColumnInfo": [
                    {"Name": "trip_date", "Type": "date"},
                    {"Name": "total_trips", "Type": "bigint"},
                ]
            }
        },
        "NextToken": None
    }

    service = AthenaService()
    result = service.execute_query("SELECT trip_date, total_trips FROM agg_daily_kpis LIMIT 1")
    assert len(result) == 1
    assert result[0]["trip_date"] == "2025-09-01"
    assert result[0]["total_trips"] == "45230"

def test_execute_query_raises_on_failure(mock_athena_client):
    mock_athena_client.start_query_execution.return_value = {"QueryExecutionId": "fail-id"}
    mock_athena_client.get_query_execution.return_value = {
        "QueryExecution": {
            "Status": {"State": "FAILED", "StateChangeReason": "Syntax error"}
        }
    }
    service = AthenaService()
    with pytest.raises(RuntimeError, match="Syntax error"):
        service.execute_query("SELECT * FROM nonexistent")
```

Run: `cd backend && pytest tests/test_athena.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.services.athena'`

- [ ] **Step 2: Create backend/services/athena.py**

```python
import time
import boto3
from typing import Any
from backend.config import settings

class AthenaService:
    def __init__(self):
        self.client = boto3.client("athena", region_name=settings.aws_region)
        self.workgroup = settings.athena_workgroup
        self.database = settings.athena_database

    def execute_query(self, sql: str) -> list[dict[str, Any]]:
        """Execute SQL on Athena, poll until complete, return rows as list of dicts."""
        response = self.client.start_query_execution(
            QueryString=sql,
            QueryExecutionContext={"Database": self.database},
            WorkGroup=self.workgroup,
        )
        exec_id = response["QueryExecutionId"]
        self._wait_for_completion(exec_id)
        return self._fetch_results(exec_id)

    def _wait_for_completion(self, exec_id: str) -> None:
        while True:
            result = self.client.get_query_execution(QueryExecutionId=exec_id)
            state = result["QueryExecution"]["Status"]["State"]
            if state == "SUCCEEDED":
                return
            if state in ("FAILED", "CANCELLED"):
                reason = result["QueryExecution"]["Status"].get(
                    "StateChangeReason", "Unknown error"
                )
                raise RuntimeError(f"Athena query failed: {reason}")
            time.sleep(1)

    def _fetch_results(self, exec_id: str) -> list[dict[str, Any]]:
        rows = []
        paginator = self.client.get_paginator("get_query_results")
        pages = paginator.paginate(QueryExecutionId=exec_id)
        headers = None
        for page in pages:
            result_rows = page["ResultSet"]["Rows"]
            if headers is None:
                headers = [col["VarCharValue"] for col in result_rows[0]["Data"]]
                result_rows = result_rows[1:]  # Skip header row
            for row in result_rows:
                values = [cell.get("VarCharValue", None) for cell in row["Data"]]
                rows.append(dict(zip(headers, values)))
        return rows
```

- [ ] **Step 3: Run tests — expect PASS**

```bash
cd backend && pytest tests/test_athena.py -v
```

Expected: `2 passed`

- [ ] **Step 4: Commit**

```bash
git add backend/services/athena.py backend/tests/test_athena.py
git commit -m "feat: add Athena query service with pagination"
```

---

## Task 4: LLM SQL Generation Service

**Files:**
- Create: `backend/prompts/sql_generation.py`
- Create: `backend/services/llm.py`
- Create: `backend/tests/test_llm.py`

- [ ] **Step 1: Write failing tests**

```python
# backend/tests/test_llm.py
import pytest
from unittest.mock import patch, MagicMock
from backend.services.llm import LLMService

@pytest.fixture
def llm():
    return LLMService()

def test_generate_sql_returns_string(llm):
    with patch("backend.services.llm.httpx.post") as mock_post:
        mock_post.return_value.json.return_value = {
            "response": "SELECT trip_date, total_trips FROM agg_daily_kpis LIMIT 10"
        }
        mock_post.return_value.raise_for_status = MagicMock()
        sql = llm.generate_sql("Show me total trips per day")
        assert isinstance(sql, str)
        assert "SELECT" in sql.upper()

def test_generate_sql_strips_markdown(llm):
    with patch("backend.services.llm.httpx.post") as mock_post:
        mock_post.return_value.json.return_value = {
            "response": "```sql\nSELECT * FROM agg_daily_kpis\n```"
        }
        mock_post.return_value.raise_for_status = MagicMock()
        sql = llm.generate_sql("Show everything")
        assert "```" not in sql
        assert sql.strip().startswith("SELECT")

def test_extract_sql_from_text():
    from backend.services.llm import extract_sql
    raw = "Here is the SQL:\n```sql\nSELECT trip_date FROM agg_daily_kpis\n```\nHope that helps!"
    result = extract_sql(raw)
    assert result == "SELECT trip_date FROM agg_daily_kpis"
```

Run: `cd backend && pytest tests/test_llm.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 2: Create backend/prompts/sql_generation.py**

```python
SCHEMA_CONTEXT = """
You are an expert SQL assistant for AWS Athena (Presto SQL dialect).
Generate ONLY a single valid SQL SELECT query. No explanations. No markdown.

Database: nyc_taxi_gold
Available tables and columns:

TABLE: mart_executive.agg_daily_kpis
  - trip_date DATE (partition key — ALWAYS use in WHERE for cost efficiency)
  - total_trips BIGINT
  - total_revenue DOUBLE
  - avg_fare DOUBLE
  - avg_trip_distance DOUBLE

TABLE: mart_executive.dim_date
  - date DATE
  - year INT (partition key)
  - month INT
  - day_of_week INT (1=Sunday, 7=Saturday)

TABLE: mart_executive.fact_taxi_trips
  - pickup_ts TIMESTAMP (partition keys: year INT, month INT)
  - dropoff_ts TIMESTAMP
  - vendor_id INT
  - fare_amount DOUBLE
  - trip_distance DOUBLE
  - pulocationid INT
  - dolocationid INT
  - pickup_hour INT
  - trip_duration_min DOUBLE

TABLE: mart_operations.agg_hourly_demand
  - trip_date DATE (partition key)
  - pickup_hour INT
  - total_trips BIGINT
  - avg_trip_duration DOUBLE

TABLE: mart_operations.agg_vendor_daily
  - trip_date DATE (partition key)
  - vendor_id INT (1=Creative Mobile, 2=VeriFone)
  - total_trips BIGINT
  - total_revenue DOUBLE
  - avg_fare DOUBLE

TABLE: mart_geography.agg_zone_demand
  - trip_date DATE (partition key)
  - pulocationid INT (NYC taxi zone ID)
  - total_trips BIGINT
  - total_revenue DOUBLE

Data covers: September 2025 to November 2025

RULES:
- Always use schema prefix: mart_executive.agg_daily_kpis NOT just agg_daily_kpis
- Use trip_date partition in WHERE clauses when possible
- Limit results to 1000 rows maximum
- Use Presto/Athena SQL: DATE '2025-09-01' for dates, date_format(), date_diff()
- Never use TOP, use LIMIT instead
"""

def build_prompt(user_question: str) -> str:
    return f"""{SCHEMA_CONTEXT}

Question: {user_question}

SQL Query:"""
```

- [ ] **Step 3: Create backend/services/llm.py**

```python
import re
import httpx
from backend.config import settings
from backend.prompts.sql_generation import build_prompt

def extract_sql(text: str) -> str:
    """Extract SQL from LLM response, stripping markdown fences."""
    # Try to find SQL in code fences
    match = re.search(r"```(?:sql)?\s*\n(.*?)\n```", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    # Fallback: find first SELECT statement
    match = re.search(r"(SELECT\s.+)", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text.strip()

class LLMService:
    def __init__(self):
        self.base_url = settings.ollama_url
        self.model = settings.ollama_model
        self.timeout = settings.ollama_timeout

    def generate_sql(self, user_question: str) -> str:
        """Send natural language question to Ollama, return clean SQL string."""
        prompt = build_prompt(user_question)
        response = httpx.post(
            f"{self.base_url}/api/generate",
            json={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,  # Low temp for deterministic SQL
                    "top_p": 0.9,
                    "num_predict": 512,
                },
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        raw = response.json()["response"]
        return extract_sql(raw)
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
cd backend && pytest tests/test_llm.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/prompts/sql_generation.py backend/services/llm.py backend/tests/test_llm.py
git commit -m "feat: add LLM SQL generation service with Ollama"
```

---

## Task 5: Visualization Advisor & Chart Type Selection

**Files:**
- Create: `backend/services/viz_advisor.py`
- Create: `backend/tests/test_viz_advisor.py`

- [ ] **Step 1: Write failing tests**

```python
# backend/tests/test_viz_advisor.py
import pytest
from backend.services.viz_advisor import suggest_viz

def test_time_series_detected():
    columns = ["trip_date", "total_trips"]
    rows = [{"trip_date": "2025-09-01", "total_trips": "45000"}] * 30
    result = suggest_viz(columns, rows)
    assert result["type"] == "line"
    assert result["x"] == "trip_date"
    assert result["y"] == "total_trips"

def test_bar_chart_for_categorical():
    columns = ["vendor_id", "total_revenue"]
    rows = [{"vendor_id": "1", "total_revenue": "1200000"},
            {"vendor_id": "2", "total_revenue": "980000"}]
    result = suggest_viz(columns, rows)
    assert result["type"] == "bar"

def test_table_fallback_for_many_columns():
    columns = ["trip_date", "vendor_id", "total_trips", "total_revenue", "avg_fare", "pulocationid"]
    rows = [{}] * 5
    result = suggest_viz(columns, rows)
    assert result["type"] == "table"

def test_single_value_returns_kpi():
    columns = ["total_trips"]
    rows = [{"total_trips": "1234567"}]
    result = suggest_viz(columns, rows)
    assert result["type"] == "kpi"
```

Run: `cd backend && pytest tests/test_viz_advisor.py -v`
Expected: FAIL

- [ ] **Step 2: Create backend/services/viz_advisor.py**

```python
"""
Analyzes query result shape to suggest the best visualization type.
Returns a viz_config dict consumed by the React frontend.
"""

DATE_COLUMNS = {"trip_date", "date", "pickup_date"}
TIME_COLUMNS = {"pickup_hour", "hour", "pickup_ts"}
MEASURE_COLUMNS = {"total_trips", "total_revenue", "avg_fare", "avg_trip_distance",
                   "avg_trip_duration", "revenue", "trips", "fare"}
DIMENSION_COLUMNS = {"vendor_id", "pulocationid", "dolocationid", "month", "day_of_week"}

def suggest_viz(columns: list[str], rows: list[dict]) -> dict:
    """Return a viz config dict: {type, x, y, title}"""
    if not columns or not rows:
        return {"type": "table", "columns": columns}

    # Single value → KPI card
    if len(columns) == 1 and len(rows) == 1:
        return {"type": "kpi", "label": columns[0], "value": list(rows[0].values())[0]}

    # Too many columns → table
    if len(columns) > 4:
        return {"type": "table", "columns": columns}

    col_set = set(c.lower() for c in columns)

    # Time series: has a date column + at least one measure
    date_col = next((c for c in columns if c.lower() in DATE_COLUMNS), None)
    measure_cols = [c for c in columns if c.lower() in MEASURE_COLUMNS or
                    c.lower() not in DATE_COLUMNS | DIMENSION_COLUMNS | TIME_COLUMNS]

    if date_col and measure_cols and len(rows) > 3:
        return {
            "type": "line",
            "x": date_col,
            "y": measure_cols[0],
            "series": measure_cols,
            "title": f"{measure_cols[0]} over time",
        }

    # Hour-based → bar chart (peak hours analysis)
    hour_col = next((c for c in columns if c.lower() in TIME_COLUMNS), None)
    if hour_col and measure_cols:
        return {
            "type": "bar",
            "x": hour_col,
            "y": measure_cols[0],
            "title": f"{measure_cols[0]} by hour",
        }

    # Categorical breakdown (vendor, zone) → bar chart
    dim_col = next((c for c in columns if c.lower() in DIMENSION_COLUMNS), None)
    if dim_col and measure_cols and len(rows) <= 20:
        return {
            "type": "bar",
            "x": dim_col,
            "y": measure_cols[0],
            "title": f"{measure_cols[0]} by {dim_col}",
        }

    # Default → table
    return {"type": "table", "columns": columns}
```

- [ ] **Step 3: Run tests — expect PASS**

```bash
cd backend && pytest tests/test_viz_advisor.py -v
```

Expected: `4 passed`

- [ ] **Step 4: Commit**

```bash
git add backend/services/viz_advisor.py backend/tests/test_viz_advisor.py
git commit -m "feat: add visualization advisor for automatic chart selection"
```

---

## Task 6: FastAPI Chat Router

**Files:**
- Create: `backend/routers/chat.py`
- Create: `backend/routers/schema.py`
- Create: `backend/main.py`
- Create: `backend/tests/test_chat_router.py`

- [ ] **Step 1: Write failing tests for the chat endpoint**

```python
# backend/tests/test_chat_router.py
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from backend.main import app

client = TestClient(app)

def test_chat_query_success():
    mock_sql = "SELECT trip_date, total_trips FROM mart_executive.agg_daily_kpis LIMIT 10"
    mock_rows = [{"trip_date": "2025-09-01", "total_trips": "45230"}]

    with patch("backend.routers.chat.LLMService") as mock_llm_cls, \
         patch("backend.routers.chat.AthenaService") as mock_athena_cls:

        mock_llm_cls.return_value.generate_sql.return_value = mock_sql
        mock_athena_cls.return_value.execute_query.return_value = mock_rows

        response = client.post("/chat/query", json={"question": "How many trips per day?"})

    assert response.status_code == 200
    data = response.json()
    assert data["sql"] == mock_sql
    assert len(data["rows"]) == 1
    assert "viz" in data

def test_chat_query_empty_question():
    response = client.post("/chat/query", json={"question": ""})
    assert response.status_code == 422

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
```

Run: `cd backend && pytest tests/test_chat_router.py -v`
Expected: FAIL

- [ ] **Step 2: Create backend/routers/chat.py**

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from backend.services.llm import LLMService
from backend.services.athena import AthenaService
from backend.services.viz_advisor import suggest_viz

router = APIRouter(prefix="/chat", tags=["chat"])

class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)

class QueryResponse(BaseModel):
    question: str
    sql: str
    rows: list[dict]
    columns: list[str]
    viz: dict
    row_count: int

@router.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    llm = LLMService()
    athena = AthenaService()

    # Generate SQL from natural language
    try:
        sql = llm.generate_sql(request.question)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"LLM unavailable: {str(e)}")

    # Execute on Athena
    try:
        rows = athena.execute_query(sql)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=f"Query failed: {str(e)}")

    columns = list(rows[0].keys()) if rows else []
    viz = suggest_viz(columns, rows)

    return QueryResponse(
        question=request.question,
        sql=sql,
        rows=rows,
        columns=columns,
        viz=viz,
        row_count=len(rows),
    )
```

- [ ] **Step 3: Create backend/routers/schema.py**

```python
from fastapi import APIRouter

router = APIRouter(prefix="/schema", tags=["schema"])

SCHEMA = {
    "tables": [
        {"name": "mart_executive.agg_daily_kpis", "description": "Daily KPI aggregations",
         "columns": ["trip_date", "total_trips", "total_revenue", "avg_fare", "avg_trip_distance"]},
        {"name": "mart_operations.agg_hourly_demand", "description": "Hourly demand patterns",
         "columns": ["trip_date", "pickup_hour", "total_trips", "avg_trip_duration"]},
        {"name": "mart_operations.agg_vendor_daily", "description": "Vendor performance daily",
         "columns": ["trip_date", "vendor_id", "total_trips", "total_revenue", "avg_fare"]},
        {"name": "mart_geography.agg_zone_demand", "description": "Pickup zone demand",
         "columns": ["trip_date", "pulocationid", "total_trips", "total_revenue"]},
    ],
    "date_range": {"start": "2025-09-01", "end": "2025-11-30"},
}

@router.get("")
async def get_schema():
    return SCHEMA
```

- [ ] **Step 4: Create backend/main.py**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.routers.chat import router as chat_router
from backend.routers.schema import router as schema_router

app = FastAPI(title="NYC Taxi Analytics API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(schema_router)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "nyc-taxi-analytics"}
```

- [ ] **Step 5: Run all backend tests**

```bash
cd backend && pytest tests/ -v
```

Expected: All tests pass.

- [ ] **Step 6: Start the backend and verify**

```bash
cd backend && uvicorn main:app --reload --port 8000
# In another terminal:
curl http://localhost:8000/health
```

Expected: `{"status":"ok","service":"nyc-taxi-analytics"}`

- [ ] **Step 7: Commit**

```bash
git add backend/main.py backend/routers/ backend/tests/test_chat_router.py
git commit -m "feat: add FastAPI chat router with LLM + Athena integration"
```

---

## Task 7: React Frontend

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/src/types/api.ts`
- Create: `frontend/src/hooks/useChat.ts`
- Create: `frontend/src/components/ChatPanel.tsx`
- Create: `frontend/src/components/ChartRenderer.tsx`
- Create: `frontend/src/components/QueryBadge.tsx`
- Create: `frontend/src/App.tsx`

> **Use skill:** `frontend-design:frontend-design` when implementing this task for production-quality UI

- [ ] **Step 1: Initialize React project**

```bash
cd /c/Users/sowmi/OneDrive/Projects/NYC_Taxi_AWS_Project
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install recharts axios @tailwindcss/vite
npx tailwindcss init
```

- [ ] **Step 2: Create frontend/src/types/api.ts**

```typescript
export interface QueryRequest {
  question: string;
}

export interface VizConfig {
  type: "line" | "bar" | "kpi" | "table";
  x?: string;
  y?: string;
  series?: string[];
  label?: string;
  value?: string;
  columns?: string[];
  title?: string;
}

export interface QueryResponse {
  question: string;
  sql: string;
  rows: Record<string, string>[];
  columns: string[];
  viz: VizConfig;
  row_count: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: QueryResponse;
  loading?: boolean;
  error?: string;
}
```

- [ ] **Step 3: Create frontend/src/hooks/useChat.ts**

```typescript
import { useState, useCallback } from "react";
import axios from "axios";
import type { ChatMessage, QueryResponse } from "../types/api";

const API_BASE = "http://localhost:8000";

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);

  const sendMessage = useCallback(async (question: string) => {
    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: question,
    };
    const assistantMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: "assistant",
      content: "",
      loading: true,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setLoading(true);

    try {
      const { data } = await axios.post<QueryResponse>(
        `${API_BASE}/chat/query`,
        { question }
      );
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsg.id
            ? { ...m, loading: false, response: data, content: `Found ${data.row_count} rows` }
            : m
        )
      );
    } catch (err: unknown) {
      const message = axios.isAxiosError(err)
        ? err.response?.data?.detail ?? err.message
        : "Unknown error";
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsg.id
            ? { ...m, loading: false, error: message, content: "Error" }
            : m
        )
      );
    } finally {
      setLoading(false);
    }
  }, []);

  return { messages, loading, sendMessage };
}
```

- [ ] **Step 4: Create frontend/src/components/ChartRenderer.tsx**

```typescript
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer
} from "recharts";
import type { VizConfig } from "../types/api";

interface Props {
  viz: VizConfig;
  rows: Record<string, string>[];
}

export function ChartRenderer({ viz, rows }: Props) {
  const numericRows = rows.map((r) =>
    Object.fromEntries(
      Object.entries(r).map(([k, v]) => [k, isNaN(Number(v)) ? v : Number(v)])
    )
  );

  if (viz.type === "kpi") {
    return (
      <div className="flex flex-col items-center justify-center h-32 bg-blue-50 rounded-lg">
        <div className="text-4xl font-bold text-blue-700">
          {Number(viz.value).toLocaleString()}
        </div>
        <div className="text-gray-500 mt-1">{viz.label}</div>
      </div>
    );
  }

  if (viz.type === "line") {
    return (
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={numericRows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey={viz.x} tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip />
          <Legend />
          {(viz.series ?? [viz.y!]).map((col, i) => (
            <Line key={col} type="monotone" dataKey={col}
              stroke={["#2563eb", "#16a34a", "#dc2626"][i % 3]} strokeWidth={2} dot={false} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    );
  }

  if (viz.type === "bar") {
    return (
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={numericRows}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey={viz.x} tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip />
          <Legend />
          <Bar dataKey={viz.y!} fill="#2563eb" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    );
  }

  // Table fallback
  return (
    <div className="overflow-x-auto max-h-64">
      <table className="text-xs w-full border-collapse">
        <thead>
          <tr className="bg-gray-100">
            {(viz.columns ?? Object.keys(rows[0] ?? {})).map((col) => (
              <th key={col} className="border px-2 py-1 text-left font-medium">{col}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, 100).map((row, i) => (
            <tr key={i} className="hover:bg-gray-50">
              {(viz.columns ?? Object.keys(row)).map((col) => (
                <td key={col} className="border px-2 py-1">{row[col] ?? "-"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
```

- [ ] **Step 5: Create frontend/src/components/QueryBadge.tsx**

```typescript
import { useState } from "react";

interface Props { sql: string; }

export function QueryBadge({ sql }: Props) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="mt-2">
      <button
        onClick={() => setExpanded(!expanded)}
        className="text-xs text-blue-500 underline"
      >
        {expanded ? "Hide SQL ▲" : "View SQL ▼"}
      </button>
      {expanded && (
        <pre className="mt-1 p-2 bg-gray-900 text-green-300 text-xs rounded overflow-x-auto">
          {sql}
        </pre>
      )}
    </div>
  );
}
```

- [ ] **Step 6: Create frontend/src/components/ChatPanel.tsx**

```typescript
import { useState, useRef, useEffect } from "react";
import type { ChatMessage } from "../types/api";
import { ChartRenderer } from "./ChartRenderer";
import { QueryBadge } from "./QueryBadge";

const SUGGESTED = [
  "Show total trips per day for September 2025",
  "Which hour has the most pickups on weekdays?",
  "Compare revenue between vendor 1 and vendor 2",
  "What are the top 10 busiest pickup zones?",
];

interface Props {
  messages: ChatMessage[];
  loading: boolean;
  onSend: (q: string) => void;
}

export function ChatPanel({ messages, loading, onSend }: Props) {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  const submit = () => {
    const q = input.trim();
    if (!q || loading) return;
    onSend(q);
    setInput("");
  };

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="text-center text-gray-400 mt-8">
            <p className="text-lg font-medium">Ask about NYC Taxi data</p>
            <div className="mt-4 grid grid-cols-1 gap-2">
              {SUGGESTED.map((s) => (
                <button key={s} onClick={() => onSend(s)}
                  className="text-left text-sm bg-blue-50 hover:bg-blue-100 text-blue-700 px-3 py-2 rounded-lg transition">
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((msg) => (
          <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[85%] rounded-xl px-4 py-3 ${
              msg.role === "user" ? "bg-blue-600 text-white" : "bg-white border shadow-sm"
            }`}>
              {msg.loading ? (
                <div className="flex items-center space-x-2 text-gray-400">
                  <div className="animate-bounce">●</div><div className="animate-bounce delay-100">●</div><div className="animate-bounce delay-200">●</div>
                </div>
              ) : msg.error ? (
                <p className="text-red-600 text-sm">{msg.error}</p>
              ) : msg.response ? (
                <div>
                  <p className="text-sm text-gray-600 mb-2">
                    {msg.response.row_count} rows returned
                  </p>
                  <ChartRenderer viz={msg.response.viz} rows={msg.response.rows} />
                  <QueryBadge sql={msg.response.sql} />
                </div>
              ) : (
                <p className="text-sm">{msg.content}</p>
              )}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="border-t p-4">
        <div className="flex space-x-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
            placeholder="Ask a question about NYC taxi data..."
            className="flex-1 border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
            disabled={loading}
          />
          <button onClick={submit} disabled={loading}
            className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700 disabled:opacity-50">
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 7: Create frontend/src/App.tsx**

```typescript
import { useChat } from "./hooks/useChat";
import { ChatPanel } from "./components/ChatPanel";

export default function App() {
  const { messages, loading, sendMessage } = useChat();

  return (
    <div className="flex flex-col h-screen bg-gray-50">
      <header className="bg-white border-b px-6 py-3 flex items-center">
        <div>
          <h1 className="text-lg font-bold text-gray-900">NYC Taxi Analytics</h1>
          <p className="text-xs text-gray-500">Powered by local LLM + AWS Athena</p>
        </div>
      </header>
      <main className="flex-1 overflow-hidden max-w-4xl w-full mx-auto">
        <ChatPanel messages={messages} loading={loading} onSend={sendMessage} />
      </main>
    </div>
  );
}
```

- [ ] **Step 8: Run the frontend**

```bash
cd frontend && npm run dev
```

Open http://localhost:5173 and verify the chat interface loads with suggested questions.

- [ ] **Step 9: Commit**

```bash
git add frontend/
git commit -m "feat: add React chat frontend with dynamic chart rendering"
```

---

## Task 8: Playwright E2E Tests

**Files:**
- Create: `frontend/e2e/chat.spec.ts`

> **Use skill:** `playwright` plugin for running and debugging these tests

- [ ] **Step 1: Install Playwright**

```bash
cd frontend && npm install -D @playwright/test
npx playwright install chromium
```

- [ ] **Step 2: Write E2E tests**

```typescript
// frontend/e2e/chat.spec.ts
import { test, expect } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("http://localhost:5173");
});

test("shows suggested questions on load", async ({ page }) => {
  await expect(page.getByText("Ask about NYC Taxi data")).toBeVisible();
  await expect(page.getByText("Show total trips per day")).toBeVisible();
});

test("can type and submit a question", async ({ page }) => {
  const input = page.getByPlaceholder("Ask a question about NYC taxi data...");
  await input.fill("How many trips in September 2025?");
  await page.getByRole("button", { name: "Send" }).click();

  // User message appears
  await expect(page.getByText("How many trips in September 2025?")).toBeVisible();

  // Loading indicator appears
  await expect(page.locator(".animate-bounce").first()).toBeVisible();
});

test("suggested question button sends message", async ({ page }) => {
  await page.getByText("Show total trips per day for September 2025").click();
  await expect(page.getByText("Show total trips per day for September 2025")).toBeVisible();
});
```

- [ ] **Step 3: Run E2E tests (requires backend + frontend running)**

```bash
# In terminal 1: cd backend && uvicorn main:app --port 8000
# In terminal 2: cd frontend && npm run dev
# In terminal 3:
cd frontend && npx playwright test --reporter=line
```

Expected: 3 passed

- [ ] **Step 4: Commit**

```bash
git add frontend/e2e/ frontend/playwright.config.ts
git commit -m "test: add Playwright E2E tests for chat interface"
```

---

## Claude Code Workflow: Skills & Hooks Reference

| Task | Skill to Invoke |
|------|----------------|
| Planning new features | `/superpowers:writing-plans` |
| Before implementing any feature | `/superpowers:brainstorming` |
| Building/improving UI components | `/frontend-design:frontend-design` |
| Debugging test failures | `/superpowers:systematic-debugging` |
| Running E2E browser tests | Use `playwright` plugin tools |
| Profiling Athena tables | `/data-engineering:profiling-tables` |
| Analyzing query results | `/data-engineering:analyzing-data` |
| Code review before PR | `/superpowers:requesting-code-review` |
| Claiming something is complete | `/superpowers:verification-before-completion` |
| Implementing this plan | `/superpowers:subagent-driven-development` |

---

## Self-Review Checklist

- [x] Local LLM setup covered (Ollama + SQLCoder)
- [x] Athena connection with real schema context
- [x] Text-to-SQL prompt with all Gold layer tables
- [x] SQL extraction from LLM markdown output
- [x] Visualization auto-selection (line/bar/kpi/table)
- [x] FastAPI CORS configured for local dev
- [x] All services have unit tests with mocks
- [x] React frontend with hooks + recharts
- [x] Playwright E2E tests
- [x] CLAUDE.md updated with full context
- [x] .claude/settings.json with hooks
- [x] Commit at each task
