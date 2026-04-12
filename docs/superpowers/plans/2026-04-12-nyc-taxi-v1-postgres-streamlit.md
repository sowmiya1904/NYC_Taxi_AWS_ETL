# NYC Taxi Text-to-SQL V1 — PostgreSQL + Streamlit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local chat app where users ask natural language questions about NYC taxi data and get interactive Plotly charts — powered by Ollama (SQLCoder), local PostgreSQL, and Streamlit — with zero AWS costs.

**Architecture:** A one-time loading script reads the pre-computed Gold mart Parquet files directly from S3 (using s3fs + pandas) and writes 5 Gold tables into PostgreSQL (Docker). No transformation needed — the AWS Glue jobs already produced the Gold aggregations. The Streamlit app sends user questions to Ollama to generate SQL, executes on PostgreSQL, and auto-selects a Plotly Express chart based on the result shape — all in one Python process, no FastAPI needed.

**Tech Stack:** Python 3.11, PostgreSQL 16 (Docker), Ollama + sqlcoder:7b, Streamlit 1.35, Plotly Express, pandas, SQLAlchemy 2.0, psycopg2-binary, pytest

---

## File Structure

```
NYC_Taxi_AWS_Project/
├── docker-compose.yml              # PostgreSQL 16 + pgAdmin (optional)
├── .env.example                    # DB credentials + Ollama config template
├── .env                            # Local secrets (gitignored)
├── requirements.txt                # All Python dependencies
├── infra/
│   └── load_to_postgres.py         # One-time: S3 Gold parquet → PostgreSQL (reads pre-computed Gold marts directly)
├── app/
│   ├── main.py                     # Streamlit entry point — chat UI, state, layout
│   ├── config.py                   # Pydantic settings loaded from .env
│   ├── services/
│   │   ├── db.py                   # SQLAlchemy engine + execute_query() → pd.DataFrame
│   │   └── llm.py                  # Ollama client + generate_sql() + extract_sql()
│   ├── viz/
│   │   └── advisor.py              # suggest_chart(df) → plotly Figure
│   └── prompts/
│       └── sql_generation.py       # PostgreSQL schema context + build_prompt()
└── tests/
    ├── conftest.py                 # Shared fixtures (in-memory SQLite for DB tests)
    ├── test_db.py
    ├── test_llm.py
    └── test_viz.py
```

---

## Task 1: Docker, Dependencies & Project Bootstrap

**Files:**
- Create: `docker-compose.yml`
- Create: `.env.example`
- Create: `.env`
- Create: `requirements.txt`
- Create: `.gitignore` (append)

- [ ] **Step 1: Create docker-compose.yml**

```yaml
# docker-compose.yml
version: "3.9"
services:
  postgres:
    image: postgres:16-alpine
    container_name: nyc_taxi_postgres
    environment:
      POSTGRES_USER: taxi
      POSTGRES_PASSWORD: taxi123
      POSTGRES_DB: nyc_taxi
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped

volumes:
  postgres_data:
```

- [ ] **Step 2: Create .env.example**

```bash
# .env.example — copy to .env and fill in values
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=taxi
POSTGRES_PASSWORD=taxi123
POSTGRES_DB=nyc_taxi

OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=sqlcoder:7b
OLLAMA_TIMEOUT=120

# AWS — used only by infra/load_to_postgres.py to read S3 Gold parquet
AWS_ACCESS_KEY_ID=your-access-key-here
AWS_SECRET_ACCESS_KEY=your-secret-key-here
AWS_REGION=us-east-1
S3_GOLD_BUCKET=your-bucket-name
S3_GOLD_PREFIX=gold
```

- [ ] **Step 3: Create .env (actual local config)**

```bash
# Copy from example — values match the docker-compose defaults
cp .env.example .env
```

- [ ] **Step 4: Create requirements.txt**

```
streamlit==1.35.0
plotly==5.22.0
pandas==2.2.2
sqlalchemy==2.0.30
psycopg2-binary==2.9.9
httpx==0.27.0
pydantic==2.7.1
pydantic-settings==2.3.0
pytest==8.2.0
pytest-mock==3.14.0
pyarrow==16.0.0
boto3==1.34.0
s3fs==2024.3.1
```

- [ ] **Step 5: Append to .gitignore**

```
.env
__pycache__/
.pytest_cache/
*.pyc
postgres_data/
```

- [ ] **Step 6: Start PostgreSQL and verify**

```bash
docker compose up -d
docker compose ps
```

Expected output: `nyc_taxi_postgres` shows `Up` status.

```bash
docker exec -it nyc_taxi_postgres psql -U taxi -d nyc_taxi -c "SELECT version();"
```

Expected: PostgreSQL 16.x version string.

- [ ] **Step 7: Install Ollama model**

```bash
ollama pull sqlcoder:7b
ollama list
```

Expected: `sqlcoder:7b` appears in the list.

- [ ] **Step 8: Install Python dependencies**

```bash
pip install -r requirements.txt
```

- [ ] **Step 9: Commit bootstrap**

```bash
git add docker-compose.yml .env.example requirements.txt .gitignore
git commit -m "feat: bootstrap postgres+streamlit v1 project"
```

---

## Task 2: Config Module

**Files:**
- Create: `app/config.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_config.py
from app.config import settings

def test_postgres_dsn():
    dsn = settings.postgres_dsn
    assert dsn.startswith("postgresql+psycopg2://")
    assert "nyc_taxi" in dsn

def test_ollama_defaults():
    assert settings.ollama_model == "sqlcoder:7b"
    assert settings.ollama_timeout == 120

def test_s3_storage_options_keys():
    opts = settings.s3_storage_options
    assert "key" in opts
    assert "secret" in opts
```

Run: `pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.config'`

- [ ] **Step 2: Create app/config.py**

```python
# app/config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "taxi"
    postgres_password: str = "taxi123"
    postgres_db: str = "nyc_taxi"

    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "sqlcoder:7b"
    ollama_timeout: int = 120

    # AWS / S3 — used by infra/load_to_postgres.py
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"
    s3_gold_bucket: str = ""
    s3_gold_prefix: str = "gold"

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def s3_storage_options(self) -> dict:
        """Storage options for pandas/s3fs when reading S3 parquet files."""
        return {
            "key": self.aws_access_key_id,
            "secret": self.aws_secret_access_key,
        }

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

settings = Settings()
```

- [ ] **Step 3: Create tests/conftest.py**

```python
# tests/conftest.py
import pytest
import pandas as pd
from sqlalchemy import create_engine, text

@pytest.fixture(scope="session")
def sqlite_engine():
    """In-memory SQLite engine for DB tests — no Docker required."""
    engine = create_engine("sqlite:///:memory:")
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE agg_daily_kpis (
                trip_date TEXT,
                total_trips INTEGER,
                total_revenue REAL,
                avg_fare REAL,
                avg_trip_distance REAL
            )
        """))
        conn.execute(text("""
            INSERT INTO agg_daily_kpis VALUES
                ('2025-09-01', 45230, 612000.50, 13.53, 3.21),
                ('2025-09-02', 47100, 638000.75, 13.54, 3.19)
        """))
        conn.commit()
    return engine
```

- [ ] **Step 4: Run test — expect PASS**

```bash
pytest tests/test_config.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add app/config.py tests/conftest.py tests/test_config.py
git commit -m "feat: add pydantic settings config"
```

---

## Task 3: Database Service

**Files:**
- Create: `app/services/db.py`
- Create: `tests/test_db.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_db.py
import pandas as pd
import pytest
from app.services.db import execute_query

def test_execute_query_returns_dataframe(sqlite_engine, monkeypatch):
    monkeypatch.setattr("app.services.db.get_engine", lambda: sqlite_engine)
    df = execute_query("SELECT trip_date, total_trips FROM agg_daily_kpis")
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["trip_date", "total_trips"]
    assert len(df) == 2

def test_execute_query_bad_sql_raises(sqlite_engine, monkeypatch):
    monkeypatch.setattr("app.services.db.get_engine", lambda: sqlite_engine)
    with pytest.raises(Exception):
        execute_query("SELECT * FROM nonexistent_table_xyz")

def test_execute_query_returns_empty_for_no_rows(sqlite_engine, monkeypatch):
    monkeypatch.setattr("app.services.db.get_engine", lambda: sqlite_engine)
    df = execute_query(
        "SELECT * FROM agg_daily_kpis WHERE trip_date = '1900-01-01'"
    )
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 0
```

Run: `pytest tests/test_db.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.db'`

- [ ] **Step 2: Create app/services/db.py**

```python
# app/services/db.py
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from app.config import settings

_engine: Engine | None = None

def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(settings.postgres_dsn, pool_pre_ping=True)
    return _engine

def execute_query(sql: str) -> pd.DataFrame:
    """Execute a SELECT query and return results as a DataFrame.

    Raises:
        sqlalchemy.exc.SQLAlchemyError: on bad SQL or connection failure.
    """
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text(sql))
        rows = result.fetchall()
        columns = list(result.keys())
    return pd.DataFrame(rows, columns=columns)
```

- [ ] **Step 3: Run tests — expect PASS**

```bash
pytest tests/test_db.py -v
```

Expected: `3 passed`

- [ ] **Step 4: Commit**

```bash
git add app/services/db.py tests/test_db.py
git commit -m "feat: add PostgreSQL query service"
```

---

## Task 4: Data Loading Script (S3 Gold Parquet → PostgreSQL)

**Files:**
- Create: `infra/load_to_postgres.py`

> The AWS Glue jobs already computed all Gold aggregations and stored them as Snappy-compressed Parquet under `s3://<bucket>/gold/`. This script reads those files directly using s3fs + pandas and loads them into PostgreSQL. No transformation needed.

- [ ] **Step 1: Fill in .env with real AWS credentials and bucket name**

Open `.env` and set the four AWS/S3 vars:

```bash
AWS_ACCESS_KEY_ID=<your-iam-access-key>
AWS_SECRET_ACCESS_KEY=<your-iam-secret>
AWS_REGION=us-east-1
S3_GOLD_BUCKET=<your-bucket-name>      # e.g. nyc-taxi-analytics-abc123
S3_GOLD_PREFIX=gold                    # the path prefix inside the bucket
```

The IAM user needs `s3:GetObject` and `s3:ListBucket` on the Gold bucket.

- [ ] **Step 2: Create infra/load_to_postgres.py**

```python
# infra/load_to_postgres.py
"""
One-time data loader: S3 Gold Parquet → PostgreSQL.

The AWS Glue jobs already produced all Gold aggregation tables as
Snappy-compressed Parquet under s3://<bucket>/gold/mart_*/...
This script reads those files directly via s3fs + pandas and writes
them into the local PostgreSQL database.

Usage:
    python infra/load_to_postgres.py

Prerequisites:
    - .env contains AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY,
      S3_GOLD_BUCKET, S3_GOLD_PREFIX
    - docker compose up -d  (PostgreSQL must be running)
    - pip install -r requirements.txt
"""
import sys
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.config import settings

# Maps PostgreSQL table name → S3 prefix under gold/
GOLD_TABLES: dict[str, str] = {
    "agg_daily_kpis":    "mart_executive/agg_daily_kpis",
    "dim_date":          "mart_executive/dim_date",
    "agg_hourly_demand": "mart_operations/agg_hourly_demand",
    "agg_vendor_daily":  "mart_operations/agg_vendor_daily",
    "agg_zone_demand":   "mart_geography/agg_zone_demand",
}


def s3_path(mart_subpath: str) -> str:
    return f"s3://{settings.s3_gold_bucket}/{settings.s3_gold_prefix}/{mart_subpath}/"


def load_from_s3(table_name: str, mart_subpath: str) -> pd.DataFrame:
    """Read all Parquet files under the S3 prefix into a single DataFrame.

    pandas.read_parquet() with s3fs automatically handles:
    - Hive-partitioned directories (e.g. trip_date=2025-09-01/)
    - Multiple .parquet files per partition
    - Snappy compression
    """
    path = s3_path(mart_subpath)
    print(f"  [{table_name}] reading {path} ...", end=" ", flush=True)
    df = pd.read_parquet(path, storage_options=settings.s3_storage_options)
    print(f"{len(df):,} rows")
    return df


def write_to_postgres(table_name: str, df: pd.DataFrame, engine) -> None:
    print(f"  [{table_name}] writing {len(df):,} rows to postgres ...", end=" ", flush=True)
    df.to_sql(
        table_name,
        engine,
        if_exists="replace",
        index=False,
        method="multi",
        chunksize=10_000,
    )
    print("done")


def main() -> None:
    print("NYC Taxi — S3 Gold → PostgreSQL Loader")
    print(f"Bucket : s3://{settings.s3_gold_bucket}/{settings.s3_gold_prefix}/\n")

    engine = create_engine(settings.postgres_dsn)

    for table_name, mart_subpath in GOLD_TABLES.items():
        df = load_from_s3(table_name, mart_subpath)
        write_to_postgres(table_name, df, engine)

    print("\nRow counts (verification):")
    with engine.connect() as conn:
        for table_name in GOLD_TABLES:
            count = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
            print(f"  {table_name}: {count:,} rows")

    print("\nDone! Database is ready.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Run the loader (PostgreSQL + .env AWS creds must be set)**

```bash
python infra/load_to_postgres.py
```

Expected output (approximate):
```
NYC Taxi — S3 Gold → PostgreSQL Loader
Bucket : s3://your-bucket-name/gold/

  [agg_daily_kpis] reading s3://your-bucket-name/gold/mart_executive/agg_daily_kpis/ ... 91 rows
  [agg_daily_kpis] writing 91 rows to postgres ... done
  [dim_date] reading s3://your-bucket-name/gold/mart_executive/dim_date/ ... 91 rows
  [dim_date] writing 91 rows to postgres ... done
  [agg_hourly_demand] reading s3://your-bucket-name/gold/mart_operations/agg_hourly_demand/ ... 2,184 rows
  [agg_hourly_demand] writing 2,184 rows to postgres ... done
  [agg_vendor_daily] reading s3://your-bucket-name/gold/mart_operations/agg_vendor_daily/ ... 182 rows
  [agg_vendor_daily] writing 182 rows to postgres ... done
  [agg_zone_demand] reading s3://your-bucket-name/gold/mart_geography/agg_zone_demand/ ... 22,140 rows
  [agg_zone_demand] writing 22,140 rows to postgres ... done

Row counts (verification):
  agg_daily_kpis: 91 rows
  dim_date: 91 rows
  agg_hourly_demand: 2,184 rows
  agg_vendor_daily: 182 rows
  agg_zone_demand: 22,140 rows

Done! Database is ready.
```

If you see `NoCredentialsError`, check `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in `.env`.
If you see `NoSuchBucket`, check `S3_GOLD_BUCKET` in `.env`.

- [ ] **Step 4: Verify data in PostgreSQL**

```bash
docker exec -it nyc_taxi_postgres psql -U taxi -d nyc_taxi -c \
  "SELECT trip_date, total_trips, round(avg_fare::numeric,2) AS avg_fare FROM agg_daily_kpis ORDER BY trip_date LIMIT 5;"
```

Expected: 5 rows with trip dates from 2025-09 and realistic values (~40,000–50,000 trips/day, ~$13 avg fare).

- [ ] **Step 5: Commit**

```bash
git add infra/load_to_postgres.py .env.example requirements.txt
git commit -m "feat: add S3 Gold parquet → postgres loader"
```

---

## Task 5: SQL Prompt with PostgreSQL Schema

**Files:**
- Create: `app/prompts/sql_generation.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_prompts.py
from app.prompts.sql_generation import build_prompt

def test_prompt_contains_table_names():
    prompt = build_prompt("How many trips per day?")
    assert "agg_daily_kpis" in prompt
    assert "agg_hourly_demand" in prompt
    assert "agg_zone_demand" in prompt

def test_prompt_contains_question():
    question = "What is the busiest hour on weekdays?"
    prompt = build_prompt(question)
    assert question in prompt

def test_prompt_ends_with_sql_cue():
    prompt = build_prompt("test question")
    assert prompt.strip().endswith("SELECT") or "SELECT" in prompt[-50:]
```

Run: `pytest tests/test_prompts.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 2: Create app/prompts/sql_generation.py**

```python
# app/prompts/sql_generation.py
"""
PostgreSQL schema context and prompt builder for SQLCoder / Llama3.
All SQL examples use standard PostgreSQL syntax (not Presto/Athena).
"""

SCHEMA_CONTEXT = """### PostgreSQL SQL tables, with their properties:
#
# agg_daily_kpis (trip_date DATE, total_trips BIGINT, total_revenue FLOAT,
#                 avg_fare FLOAT, avg_trip_distance FLOAT)
#
# dim_date (date DATE, year INT, month INT, day_of_week INT)
#   day_of_week: 1=Monday, 7=Sunday
#
# agg_hourly_demand (trip_date DATE, pickup_hour INT, total_trips BIGINT,
#                    avg_trip_duration FLOAT)
#   pickup_hour: 0-23
#
# agg_vendor_daily (trip_date DATE, vendor_id INT, total_trips BIGINT,
#                   total_revenue FLOAT, avg_fare FLOAT)
#   vendor_id: 1=Creative Mobile Technologies, 2=VeriFone Inc
#
# agg_zone_demand (trip_date DATE, pulocationid INT, total_trips BIGINT,
#                  total_revenue FLOAT)
#   pulocationid: NYC Taxi Zone ID (1-265)
#
# Data range: 2025-09-01 to 2025-11-30
#
# Rules:
# - Use standard PostgreSQL syntax
# - Wrap date literals as DATE '2025-09-01' or '2025-09-01'::date
# - Use EXTRACT(MONTH FROM trip_date) for month filtering
# - Always include ORDER BY for time series
# - LIMIT to 1000 rows maximum
# - Only write SELECT statements
"""

def build_prompt(user_question: str) -> str:
    """Build a SQLCoder-compatible prompt for text-to-SQL generation."""
    return f"""{SCHEMA_CONTEXT}
### A query to answer: {user_question}
SELECT"""
```

- [ ] **Step 3: Run tests — expect PASS**

```bash
pytest tests/test_prompts.py -v
```

Expected: `3 passed`

- [ ] **Step 4: Commit**

```bash
git add app/prompts/sql_generation.py tests/test_prompts.py
git commit -m "feat: add PostgreSQL schema prompt for SQLCoder"
```

---

## Task 6: LLM Service (Ollama)

**Files:**
- Create: `app/services/llm.py`
- Create: `tests/test_llm.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_llm.py
import pytest
from unittest.mock import patch, MagicMock
from app.services.llm import extract_sql, generate_sql

def test_extract_sql_strips_markdown():
    raw = "```sql\nSELECT * FROM agg_daily_kpis\n```"
    result = extract_sql(raw)
    assert result == "SELECT * FROM agg_daily_kpis"
    assert "```" not in result

def test_extract_sql_handles_plain_select():
    raw = "SELECT trip_date, total_trips FROM agg_daily_kpis LIMIT 10"
    assert extract_sql(raw) == raw

def test_extract_sql_prepends_missing_select():
    # SQLCoder prompt ends with "SELECT" — model returns rest of query
    raw = "trip_date, total_trips FROM agg_daily_kpis"
    result = extract_sql(raw, prepend_select=True)
    assert result.upper().startswith("SELECT")

def test_generate_sql_calls_ollama(mocker):
    mock_post = mocker.patch("app.services.llm.httpx.post")
    mock_post.return_value.raise_for_status = MagicMock()
    mock_post.return_value.json.return_value = {
        "response": "trip_date, total_trips FROM agg_daily_kpis LIMIT 10"
    }
    sql = generate_sql("Show trips per day")
    assert "SELECT" in sql.upper()
    mock_post.assert_called_once()

def test_generate_sql_raises_on_timeout(mocker):
    import httpx
    mocker.patch("app.services.llm.httpx.post", side_effect=httpx.TimeoutException("timeout"))
    with pytest.raises(RuntimeError, match="LLM"):
        generate_sql("test question")
```

Run: `pytest tests/test_llm.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 2: Create app/services/llm.py**

```python
# app/services/llm.py
import re
import httpx
from app.config import settings
from app.prompts.sql_generation import build_prompt

def extract_sql(text: str, prepend_select: bool = False) -> str:
    """Clean LLM output to a bare SQL string."""
    # Strip markdown code fences
    match = re.search(r"```(?:sql)?\s*\n?(.*?)(?:\n```|$)", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1).strip()

    # If text starts with SELECT already, return as-is
    if re.match(r"^\s*SELECT", text, re.IGNORECASE):
        return text.strip()

    # SQLCoder prompt ends with "SELECT" — model returns the rest
    if prepend_select:
        return f"SELECT {text.strip()}"

    # Last resort: find SELECT anywhere in the text
    sel = re.search(r"(SELECT\s.+)", text, re.DOTALL | re.IGNORECASE)
    if sel:
        return sel.group(1).strip()

    return text.strip()

def generate_sql(question: str) -> str:
    """Send question to Ollama SQLCoder, return clean SQL string.

    Raises:
        RuntimeError: if Ollama is unreachable or returns an error.
    """
    prompt = build_prompt(question)
    try:
        response = httpx.post(
            f"{settings.ollama_url}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "top_p": 0.9,
                    "num_predict": 300,
                    "stop": [";", "\n\n"],
                },
            },
            timeout=settings.ollama_timeout,
        )
        response.raise_for_status()
    except httpx.TimeoutException as e:
        raise RuntimeError(f"LLM request timed out after {settings.ollama_timeout}s") from e
    except httpx.HTTPError as e:
        raise RuntimeError(f"LLM request failed: {e}") from e

    raw = response.json().get("response", "")
    return extract_sql(raw, prepend_select=True)
```

- [ ] **Step 3: Run tests — expect PASS**

```bash
pytest tests/test_llm.py -v
```

Expected: `5 passed`

- [ ] **Step 4: Commit**

```bash
git add app/services/llm.py tests/test_llm.py
git commit -m "feat: add Ollama LLM service for SQL generation"
```

---

## Task 7: Visualization Advisor

**Files:**
- Create: `app/viz/advisor.py`
- Create: `tests/test_viz.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_viz.py
import pandas as pd
import plotly.graph_objects as go
from app.viz.advisor import suggest_chart

def test_time_series_returns_line_chart():
    df = pd.DataFrame({
        "trip_date": pd.date_range("2025-09-01", periods=30),
        "total_trips": range(30),
    })
    fig = suggest_chart(df)
    assert isinstance(fig, go.Figure)
    # Line chart has at least one scatter trace with mode containing "lines"
    assert any("lines" in (t.mode or "") for t in fig.data)

def test_categorical_returns_bar_chart():
    df = pd.DataFrame({
        "vendor_id": [1, 2],
        "total_revenue": [1_200_000, 980_000],
    })
    fig = suggest_chart(df)
    assert isinstance(fig, go.Figure)
    assert any(t.type == "bar" for t in fig.data)

def test_single_value_returns_indicator():
    df = pd.DataFrame({"total_trips": [1_234_567]})
    fig = suggest_chart(df)
    assert isinstance(fig, go.Figure)
    assert any(t.type == "indicator" for t in fig.data)

def test_many_columns_returns_table():
    df = pd.DataFrame({
        "trip_date": ["2025-09-01"],
        "vendor_id": [1],
        "total_trips": [100],
        "total_revenue": [1000.0],
        "avg_fare": [10.0],
        "pulocationid": [132],
    })
    fig = suggest_chart(df)
    assert isinstance(fig, go.Figure)
    assert any(t.type == "table" for t in fig.data)

def test_hourly_bar_chart():
    df = pd.DataFrame({
        "pickup_hour": list(range(24)),
        "total_trips": [1000 + i * 100 for i in range(24)],
    })
    fig = suggest_chart(df)
    assert isinstance(fig, go.Figure)
    assert any(t.type == "bar" for t in fig.data)
```

Run: `pytest tests/test_viz.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 2: Create app/viz/advisor.py**

```python
# app/viz/advisor.py
"""
Inspects a pandas DataFrame and returns an appropriate Plotly Figure.
No configuration needed — chart type is inferred automatically.
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

_DATE_COLS = {"trip_date", "date", "pickup_date"}
_TIME_COLS = {"pickup_hour", "hour"}
_DIMENSION_COLS = {"vendor_id", "pulocationid", "dolocationid", "month", "day_of_week", "year"}
_MEASURE_COLS = {
    "total_trips", "total_revenue", "avg_fare", "avg_trip_distance",
    "avg_trip_duration", "revenue", "trips",
}

def _col_names(df: pd.DataFrame) -> set[str]:
    return set(df.columns.str.lower())

def suggest_chart(df: pd.DataFrame) -> go.Figure:
    """Return a Plotly Figure best suited to the DataFrame's shape."""
    if df.empty:
        return go.Figure().update_layout(
            title="No results returned",
            annotations=[{"text": "Query returned no rows.", "showarrow": False,
                          "font": {"size": 16}, "xref": "paper", "yref": "paper",
                          "x": 0.5, "y": 0.5}]
        )

    cols = _col_names(df)
    num_cols = len(df.columns)

    # --- Single value: KPI indicator ---
    if num_cols == 1 and len(df) == 1:
        col = df.columns[0]
        val = df.iloc[0, 0]
        return go.Figure(go.Indicator(
            mode="number",
            value=float(val) if pd.notna(val) else 0,
            title={"text": col.replace("_", " ").title()},
            number={"font": {"size": 64}},
        )).update_layout(height=250)

    # --- Too many columns: table ---
    if num_cols > 5:
        return go.Figure(go.Table(
            header={"values": list(df.columns),
                    "fill_color": "#2563eb",
                    "font": {"color": "white", "size": 12},
                    "align": "left"},
            cells={"values": [df[c].astype(str).tolist() for c in df.columns],
                   "fill_color": [["#f9fafb", "#ffffff"] * (len(df) // 2 + 1)],
                   "align": "left", "font": {"size": 11}},
        )).update_layout(margin={"t": 10, "b": 10})

    # --- Time series: date column + measure ---
    date_col = next((c for c in df.columns if c.lower() in _DATE_COLS), None)
    measure_cols = [c for c in df.columns if c.lower() in _MEASURE_COLS
                    or (c.lower() not in _DATE_COLS | _TIME_COLS | _DIMENSION_COLS
                        and pd.api.types.is_numeric_dtype(df[c]))]

    if date_col and measure_cols and len(df) > 3:
        fig = px.line(
            df.sort_values(date_col),
            x=date_col,
            y=measure_cols,
            title=f"{', '.join(measure_cols)} over time",
            markers=len(df) < 60,
        )
        fig.update_layout(xaxis_title="Date", legend_title="Metric")
        return fig

    # --- Hourly: pickup_hour column ---
    hour_col = next((c for c in df.columns if c.lower() in _TIME_COLS), None)
    if hour_col and measure_cols:
        fig = px.bar(
            df.sort_values(hour_col),
            x=hour_col,
            y=measure_cols[0],
            title=f"{measure_cols[0].replace('_', ' ').title()} by Hour",
            color_discrete_sequence=["#2563eb"],
        )
        fig.update_layout(xaxis={"dtick": 1}, bargap=0.1)
        return fig

    # --- Categorical: dimension + measure ---
    dim_col = next((c for c in df.columns if c.lower() in _DIMENSION_COLS), None)
    if dim_col and measure_cols and len(df) <= 30:
        fig = px.bar(
            df.sort_values(measure_cols[0], ascending=False),
            x=dim_col,
            y=measure_cols[0],
            title=f"{measure_cols[0].replace('_', ' ').title()} by {dim_col.replace('_', ' ').title()}",
            color_discrete_sequence=["#2563eb"],
        )
        return fig

    # --- Default: table ---
    return go.Figure(go.Table(
        header={"values": list(df.columns),
                "fill_color": "#2563eb",
                "font": {"color": "white", "size": 12},
                "align": "left"},
        cells={"values": [df[c].astype(str).tolist() for c in df.columns],
               "fill_color": [["#f9fafb", "#ffffff"] * (len(df) // 2 + 1)],
               "align": "left", "font": {"size": 11}},
    )).update_layout(margin={"t": 10, "b": 10})
```

- [ ] **Step 3: Create `app/viz/__init__.py`**

```bash
touch app/viz/__init__.py
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/test_viz.py -v
```

Expected: `5 passed`

- [ ] **Step 5: Run full test suite**

```bash
pytest tests/ -v
```

Expected: All tests pass.

- [ ] **Step 6: Commit**

```bash
git add app/viz/ tests/test_viz.py
git commit -m "feat: add chart advisor with auto-selection (line/bar/kpi/table)"
```

---

## Task 8: Streamlit Chat Application

**Files:**
- Create: `app/main.py`
- Create: `app/__init__.py`
- Create: `app/services/__init__.py`
- Create: `app/prompts/__init__.py`

- [ ] **Step 1: Create package __init__ files**

```bash
touch app/__init__.py app/services/__init__.py app/prompts/__init__.py
```

- [ ] **Step 2: Create app/main.py**

```python
# app/main.py
"""
NYC Taxi Analytics — Streamlit Chat App
Run with: streamlit run app/main.py
"""
import streamlit as st
import pandas as pd
from sqlalchemy.exc import SQLAlchemyError
from app.services.llm import generate_sql
from app.services.db import execute_query
from app.viz.advisor import suggest_chart

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NYC Taxi Analytics",
    page_icon="🚕",
    layout="wide",
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🚕 NYC Taxi Analytics")
    st.caption("Powered by local LLM + PostgreSQL")
    st.divider()
    st.markdown("**Data Coverage**")
    st.markdown("- Sep – Nov 2025")
    st.markdown("- ~9M trips")
    st.divider()
    st.markdown("**Try asking:**")
    examples = [
        "Total trips per day in September",
        "Which hour has the most pickups?",
        "Compare revenue: vendor 1 vs vendor 2",
        "Top 10 busiest pickup zones",
        "Average fare by day of week",
        "Daily revenue trend in October",
    ]
    for ex in examples:
        if st.button(ex, use_container_width=True, key=f"ex_{ex}"):
            st.session_state["pending_question"] = ex

    st.divider()
    if st.button("🗑️ Clear chat", use_container_width=True):
        st.session_state["messages"] = []
        st.rerun()

# ── Session state ─────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state["messages"] = []

# ── Main area ─────────────────────────────────────────────────────────────────
st.title("Ask about NYC Taxi Data")

# Replay chat history
for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        if msg["role"] == "user":
            st.write(msg["content"])
        else:
            if msg.get("error"):
                st.error(msg["error"])
            else:
                st.plotly_chart(msg["figure"], use_container_width=True)
                with st.expander("View generated SQL"):
                    st.code(msg["sql"], language="sql")
                st.caption(f"{msg['row_count']:,} rows returned")

# ── Input ─────────────────────────────────────────────────────────────────────
# Handle sidebar button clicks (pre-fill from pending_question)
prefill = st.session_state.pop("pending_question", None)
question = st.chat_input("Ask a question about NYC taxi data...") or prefill

if question:
    # Show user message immediately
    st.session_state["messages"].append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.write(question)

    # Generate SQL + query + chart
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # Step 1: LLM → SQL
            try:
                sql = generate_sql(question)
            except RuntimeError as e:
                msg = f"Could not reach the LLM. Is Ollama running?\n\n`{e}`"
                st.error(msg)
                st.session_state["messages"].append(
                    {"role": "assistant", "error": msg, "sql": "", "row_count": 0}
                )
                st.stop()

            # Step 2: SQL → DataFrame
            try:
                df = execute_query(sql)
            except SQLAlchemyError as e:
                err_msg = str(e).split("\n")[0]  # First line is most readable
                error = f"SQL Error: `{err_msg}`\n\nGenerated SQL:\n```sql\n{sql}\n```"
                st.error(error)
                st.session_state["messages"].append(
                    {"role": "assistant", "error": error, "sql": sql, "row_count": 0}
                )
                st.stop()

            # Step 3: DataFrame → Chart
            fig = suggest_chart(df)
            st.plotly_chart(fig, use_container_width=True)
            with st.expander("View generated SQL"):
                st.code(sql, language="sql")
            st.caption(f"{len(df):,} rows returned")

            st.session_state["messages"].append({
                "role": "assistant",
                "figure": fig,
                "sql": sql,
                "row_count": len(df),
            })
```

- [ ] **Step 3: Run the app**

```bash
streamlit run app/main.py
```

Browser opens at http://localhost:8501. You should see:
- Left sidebar with example questions
- Main area with chat input at the bottom
- Title "Ask about NYC Taxi Data"

- [ ] **Step 4: Test with a sample question**

Click the sidebar button: **"Total trips per day in September"**

Expected:
- User message appears in chat
- Loading spinner runs for ~15-30s (first LLM call is slow)
- A line chart appears showing trips over time
- "View generated SQL" expander shows the SQL
- Row count shows "91 rows returned" (or similar)

- [ ] **Step 5: Test error handling**

Stop Ollama (`CTRL+C` in the Ollama terminal), then ask a question.

Expected: A red error box with "Could not reach the LLM. Is Ollama running?"

Restart Ollama before continuing.

- [ ] **Step 6: Commit**

```bash
git add app/main.py app/__init__.py app/services/__init__.py app/prompts/__init__.py
git commit -m "feat: add Streamlit chat app with auto-charting"
```

---

## Task 9: Final Test Run & CLAUDE.md Update

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Run complete test suite**

```bash
pytest tests/ -v --tb=short
```

Expected: All tests pass. Note any failures and fix them before proceeding.

- [ ] **Step 2: Update CLAUDE.md dev commands section**

Replace the `## Dev Commands` section in `CLAUDE.md` with:

```markdown
## Dev Commands

```bash
# 1. Start PostgreSQL (first time only — keep running)
docker compose up -d

# 2. Load Gold tables from S3 into PostgreSQL (one-time — requires AWS creds in .env)
python infra/load_to_postgres.py

# 3. Pull Ollama model (one-time)
ollama pull sqlcoder:7b

# 4. Run Streamlit app
streamlit run app/main.py     # http://localhost:8501

# 5. Run tests
pytest tests/ -v
```
```

- [ ] **Step 3: Final commit**

```bash
git add CLAUDE.md
git commit -m "docs: update CLAUDE.md with v1 postgres+streamlit commands"
```

---

## Self-Review

- [x] Docker PostgreSQL setup covered
- [x] One-time loader reads Gold Parquet directly from S3 via s3fs — no re-computation
- [x] All 5 Gold tables loaded with correct column names (as produced by Glue jobs)
- [x] Config uses pydantic-settings with .env — includes AWS/S3 vars and `s3_storage_options` property
- [x] DB service uses SQLAlchemy with monkeypatch-friendly `get_engine()`
- [x] LLM service handles timeout, HTTP errors, markdown stripping
- [x] Prompt uses PostgreSQL syntax (not Presto)
- [x] `prepend_select=True` handles SQLCoder's partial completions
- [x] Viz advisor covers: KPI, line, hourly bar, categorical bar, table
- [x] Streamlit app: sidebar examples, chat history replay, error handling, SQL expander
- [x] All services have unit tests with no real DB/LLM needed
- [x] Frequent commits at each task
- [x] No placeholders, no TBD
