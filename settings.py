"""Runtime settings. Precedence: environment variable, then .env file, then the default here."""
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent
REFERENCE_DB = ROOT / "company.db"     # the database every recorded score was measured on


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SQLA_",
        env_file=ROOT / ".env",           # found from any working directory
        env_file_encoding="utf-8-sig",    # Windows editors may add a BOM
        env_ignore_empty=True,
        extra="ignore",
        populate_by_name=True,
    )

    model: str = "qwen3:1.7b"
    ollama_url: str = "http://localhost:11434/api/chat"
    max_rows: int = Field(50, ge=1, le=1000)
    # These four keep the variable names the project and libpq already use.
    db_backend: str = Field("sqlite", validation_alias="DB_BACKEND")
    pg_host: str = Field("localhost", validation_alias="PGHOST")
    pg_port: int = Field(5432, validation_alias="PGPORT")
    pg_database: str = Field("company", validation_alias="PGDATABASE")
    sqlite_path: Path = REFERENCE_DB
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "OFF"] = "INFO"
    log_file: str = "logs/assistant.log"   # or "stderr"

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper(cls, level):
        return level.upper()

    @field_validator("sqlite_path")
    @classmethod
    def _absolute(cls, path):
        return path if path.is_absolute() else ROOT / path

    @field_validator("ollama_url")
    @classmethod
    def _chat_endpoint(cls, url):
        if not url.endswith("/api/chat"):
            raise ValueError("must be the full chat endpoint, ending in /api/chat")
        return url


settings = Settings()