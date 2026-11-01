"""
DataLens AI — Pydantic Schemas
All request/response models used across the API.
"""

from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime, timezone
import uuid


# ── QUERY ─────────────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Natural language question"
    )

    dataset_id: str = Field(
        ...,
        description="Active dataset identifier"
    )

    context: Optional[str] = Field(
        None,
        description="Optional extra context for the agents"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "question": "Show top 5 products by total revenue",
                "dataset_id": "sales_q1_2024",
            }
        }


# ── STATS ─────────────────────────────────────────────────────────────────────

class StatCard(BaseModel):
    label: str
    value: str
    delta: Optional[str] = None
    is_negative: bool = False


# ── CHART DATA ────────────────────────────────────────────────────────────────

class ChartData(BaseModel):
    labels: list[str]
    values: list[float]
    dataset_label: str = ""
    chart_type: str = "bar"


# ── TABLE RESULT ──────────────────────────────────────────────────────────────

class TableResult(BaseModel):
    headers: list[str]
    rows: list[dict[str, Any]]
    total_rows: int = 0


# ── AGENT TRACE ───────────────────────────────────────────────────────────────

class AgentTrace(BaseModel):
    parser_ms: int = 0
    sql_gen_ms: int = 0
    executor_ms: int = 0
    viz_ms: int = 0
    total_ms: int = 0


# ── QUERY RESPONSE ────────────────────────────────────────────────────────────

class QueryResponse(BaseModel):
    query_id: str = Field(
        default_factory=lambda: str(uuid.uuid4())
    )

    question: str
    answer: str
    sql: Optional[str] = None
    chart_title: Optional[str] = None

    # Backward-compatible primary chart
    chart_data: Optional[dict] = None

    # Multiple chart configurations for the dashboard
    charts: Optional[list[dict]] = None

    stats: Optional[list[dict]] = None

    # Structured intelligence outputs for dedicated frontend sections
    root_causes: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    anomalies: list[dict[str, Any]] = Field(default_factory=list)

    table: Optional[dict] = None

    agent_trace: AgentTrace = Field(
        default_factory=AgentTrace
    )

    dataset_id: str = ""

    # ── REPORT ─────────────────────────────────────────
    report_available: bool = False
    report_filename: Optional[str] = None

    # ── METADATA ───────────────────────────────────────
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    error: Optional[str] = None


# ── DATASET ───────────────────────────────────────────────────────────────────

class ColumnInfo(BaseModel):
    name: str
    dtype: str
    non_null_pct: float
    unique_count: int
    sample_values: list[str]
    description: str = ""


class DatasetStats(BaseModel):
    min: Optional[float] = None
    max: Optional[float] = None
    mean: Optional[float] = None
    std: Optional[float] = None
    median: Optional[float] = None


class DatasetSchema(BaseModel):
    dataset_id: str
    name: str
    rows: int
    columns: int

    # Renamed from 'schema' to avoid warning
    column_schema: list[ColumnInfo]

    numeric_stats: dict[str, DatasetStats] = Field(default_factory=dict)
    file_size_mb: float = 0.0

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class DatasetUploadResponse(BaseModel):
    dataset_id: str
    name: str
    rows: int
    columns: int
    message: str = "Dataset loaded successfully"


# ── HISTORY ───────────────────────────────────────────────────────────────────

class HistoryItem(BaseModel):
    query_id: str
    question: str
    dataset_id: str
    total_ms: int
    created_at: datetime
    has_chart: bool = False
    has_table: bool = False


# ── EXPORT ────────────────────────────────────────────────────────────────────

class ExportRequest(BaseModel):
    query_id: str = Field(...)
    format: str = Field(
        ...,
        pattern="^(csv|excel|json|parquet)$"
    )


# ── HEALTH ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    llm_mode: str
    model: str
    duckdb: str
    datasets_loaded: int
    version: str = "1.0.0"
