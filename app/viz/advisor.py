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
