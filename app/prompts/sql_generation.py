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
