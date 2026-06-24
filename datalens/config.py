"""
DataLens AI — Configuration Management
Loads settings from environment variables with sensible defaults.
"""

from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):

    # ── LLM ──────────────────────────────────────────────
    llm_mode: Literal["local"] = "local"
    max_tokens: int = 1000

    # Ollama (local inference)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:7b"

    # ── AGENTS ───────────────────────────────────────────
    multi_agent_mode: bool = True
    auto_visualize: bool = True
    show_sql: bool = True
    query_cache_enabled: bool = True

    # ── DATABASE ─────────────────────────────────────────
    duckdb_memory: bool = True          # In-memory DuckDB
    duckdb_path: str = "datalens.db"    # Used if memory=False
    max_rows_preview: int = 500
    max_rows_export: int = 50_000

    # ── PRIVACY ──────────────────────────────────────────
    pii_masking: bool = True
    audit_log: bool = False

    # ── SERVER ───────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True

    # ── UPLOAD ───────────────────────────────────────────
    upload_dir: str = "data/uploads"
    max_upload_mb: int = 500
    allowed_extensions: list[str] = [
        ".csv",
        ".xlsx",
        ".xls",
        ".json",
        ".parquet"
    ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()