# app/config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "taxi"
    postgres_password: str = "taxi123"
    postgres_db: str = "nyc_taxi"

    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "sqlcoder:7b"
    ollama_timeout: int = 120

    # AWS / S3 — used by infra/load_to_postgres.py
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"
    s3_gold_bucket: str = ""
    s3_gold_prefix: str = "gold"

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def s3_storage_options(self) -> dict:
        """Storage options for pandas/s3fs when reading S3 parquet files."""
        return {
            "key": self.aws_access_key_id,
            "secret": self.aws_secret_access_key,
        }

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

settings = Settings()
