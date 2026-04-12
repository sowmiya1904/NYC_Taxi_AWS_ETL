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
