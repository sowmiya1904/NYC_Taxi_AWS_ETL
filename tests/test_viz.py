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
