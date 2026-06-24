"""Health check"""
from fastapi import APIRouter
from schemas import HealthResponse
from utils.dataset_store import DatasetStore
from config import settings

router = APIRouter()
store = DatasetStore()

@router.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        llm_mode=settings.llm_mode,
        model=settings.claude_model if settings.llm_mode=="cloud" else settings.ollama_model,
        duckdb="in-memory",
        datasets_loaded=store.count(),
    )
