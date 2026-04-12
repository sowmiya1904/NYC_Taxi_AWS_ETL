"""
PostgreSQL schema context and prompt builder for SQLCoder / Llama3.
All SQL examples use standard PostgreSQL syntax (not Presto/Athena).
"""

SCHEMA_CONTEXT = """### PostgreSQL SQL tables, with their properties:
#
# agg_daily_kpis (trip_date DATE, total_trips BIGINT, total_revenue FLOAT,
#                 avg_fare FLOAT, avg_trip_distance FLOAT)
#   IMPORTANT: date column is called trip_date (NOT date)
#
# dim_date (date DATE, year INT, month INT, day_of_week INT)
#   date column is called date (NOT trip_date)
#   day_of_week: 1=Monday, 7=Sunday
#
# agg_hourly_demand (trip_date DATE, pickup_hour INT, total_trips BIGINT,
#                    avg_trip_duration FLOAT)
#   pickup_hour: 0-23
#   IMPORTANT: date column is called trip_date (NOT date)
#
# agg_vendor_daily (trip_date DATE, vendor_id INT, total_trips BIGINT,
#                   total_revenue FLOAT, avg_fare FLOAT)
#   vendor_id: 1=Creative Mobile Technologies, 2=VeriFone Inc
#   IMPORTANT: date column is called trip_date (NOT date)
#
# agg_zone_demand (trip_date DATE, pulocationid INT, total_trips BIGINT,
#                  total_revenue FLOAT)
#   pulocationid: NYC Taxi Zone ID (1-265)
#   IMPORTANT: date column is called trip_date (NOT date)
#
# Data range: 2025-09-01 to 2025-11-30
#
# Rules:
# - Use standard PostgreSQL syntax
# - Always use trip_date (not date) when querying agg_daily_kpis, agg_hourly_demand, agg_vendor_daily, agg_zone_demand
# - Use EXTRACT(MONTH FROM trip_date) for month filtering on those tables
# - Use dim_date.month or dim_date.day_of_week only when joining with dim_date
# - Always include ORDER BY for time series
# - LIMIT to 1000 rows maximum
# - Only write SELECT statements

### Example queries:

-- Q: Total trips per day in September
SELECT trip_date, total_trips
FROM agg_daily_kpis
WHERE EXTRACT(MONTH FROM trip_date) = 9
ORDER BY trip_date;

-- Q: Which hour has the most pickups?
SELECT pickup_hour, SUM(total_trips) AS total_trips
FROM agg_hourly_demand
GROUP BY pickup_hour
ORDER BY total_trips DESC
LIMIT 1;

-- Q: Compare revenue by vendor
SELECT vendor_id, SUM(total_revenue) AS total_revenue
FROM agg_vendor_daily
GROUP BY vendor_id
ORDER BY vendor_id;

-- Q: Daily revenue trend in October
SELECT trip_date, total_revenue
FROM agg_daily_kpis
WHERE EXTRACT(MONTH FROM trip_date) = 10
ORDER BY trip_date;

-- Q: Average fare by day of week
SELECT d.day_of_week, AVG(k.avg_fare) AS avg_fare
FROM agg_daily_kpis k
JOIN dim_date d ON k.trip_date = d.date
GROUP BY d.day_of_week
ORDER BY d.day_of_week;

-- Q: Top 10 busiest pickup zones
SELECT pulocationid, SUM(total_trips) AS total_trips
FROM agg_zone_demand
GROUP BY pulocationid
ORDER BY total_trips DESC
LIMIT 10;

-- Q: Compare vendor 1 vs vendor 2 revenue
SELECT vendor_id, SUM(total_trips) AS total_trips, SUM(total_revenue) AS total_revenue
FROM agg_vendor_daily
GROUP BY vendor_id
ORDER BY vendor_id;
"""


# Exact known-good SQL for each sidebar example question.
# Keys are lowercased + stripped so matching is case/whitespace-insensitive.
CANNED_QUERIES: dict[str, str] = {
    "total trips per day in september": (
        "SELECT trip_date, total_trips\n"
        "FROM agg_daily_kpis\n"
        "WHERE EXTRACT(MONTH FROM trip_date) = 9\n"
        "ORDER BY trip_date"
    ),
    "which hour has the most pickups?": (
        "SELECT pickup_hour, SUM(total_trips) AS total_trips\n"
        "FROM agg_hourly_demand\n"
        "GROUP BY pickup_hour\n"
        "ORDER BY total_trips DESC\n"
        "LIMIT 1"
    ),
    "compare revenue: vendor 1 vs vendor 2": (
        "SELECT vendor_id, SUM(total_trips) AS total_trips, SUM(total_revenue) AS total_revenue\n"
        "FROM agg_vendor_daily\n"
        "GROUP BY vendor_id\n"
        "ORDER BY vendor_id"
    ),
    "top 10 busiest pickup zones": (
        "SELECT pulocationid, SUM(total_trips) AS total_trips\n"
        "FROM agg_zone_demand\n"
        "GROUP BY pulocationid\n"
        "ORDER BY total_trips DESC\n"
        "LIMIT 10"
    ),
    "average fare by day of week": (
        "SELECT d.day_of_week, AVG(k.avg_fare) AS avg_fare\n"
        "FROM agg_daily_kpis k\n"
        "JOIN dim_date d ON k.trip_date = d.date\n"
        "GROUP BY d.day_of_week\n"
        "ORDER BY d.day_of_week"
    ),
    "daily revenue trend in october": (
        "SELECT trip_date, total_revenue\n"
        "FROM agg_daily_kpis\n"
        "WHERE EXTRACT(MONTH FROM trip_date) = 10\n"
        "ORDER BY trip_date"
    ),
}


def build_prompt(user_question: str) -> str:
    """Build a SQLCoder-compatible prompt for text-to-SQL generation."""
    return f"""{SCHEMA_CONTEXT}
### A query to answer: {user_question}
SELECT"""


def build_fix_prompt(bad_sql: str, error_msg: str, user_question: str) -> str:
    """Build a correction prompt when the generated SQL caused a DB error."""
    return f"""{SCHEMA_CONTEXT}
### The following SQL query for the question "{user_question}" caused a PostgreSQL error.

Bad SQL:
SELECT {bad_sql}

Error:
{error_msg}

### Valid table names are ONLY: agg_daily_kpis, dim_date, agg_hourly_demand, agg_vendor_daily, agg_zone_demand
### Write a corrected SQL query using ONLY those table names:
SELECT"""
