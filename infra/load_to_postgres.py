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
from sqlalchemy import create_engine, text, Date, Integer, BigInteger, Float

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


_DTYPE_MAP = {
    "agg_daily_kpis":    {"trip_date": Date()},
    "dim_date":          {"date": Date(), "year": Integer(), "month": Integer(), "day_of_week": Integer()},
    "agg_hourly_demand": {"trip_date": Date()},
    "agg_vendor_daily":  {"trip_date": Date()},
    "agg_zone_demand":   {"trip_date": Date()},
}


def write_to_postgres(table_name: str, df: pd.DataFrame, engine) -> None:
    print(f"  [{table_name}] writing {len(df):,} rows to postgres ...", end=" ", flush=True)
    df.to_sql(
        table_name,
        engine,
        if_exists="replace",
        index=False,
        method="multi",
        chunksize=10_000,
        dtype=_DTYPE_MAP.get(table_name),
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
