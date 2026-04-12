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
