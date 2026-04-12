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
