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
