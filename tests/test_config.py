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
