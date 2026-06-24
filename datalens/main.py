"""
DataLens AI — Natural Language Analytics Platform
Main FastAPI application entry point
"""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager

from api.routes import query, dataset, export, history, health
from utils.logger import setup_logger

logger = setup_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle manager."""
    logger.info("🚀 DataLens AI Platform starting up...")
    logger.info("✅ Multi-agent pipeline ready")
    logger.info("✅ DuckDB in-memory engine initialized")
    yield
    logger.info("🛑 DataLens AI Platform shutting down...")


app = FastAPI(
    title="DataLens AI",
    description="Natural Language Analytics Platform with Multi-Agent LangChain Architecture",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(health.router, prefix="/api", tags=["Health"])
app.include_router(query.router, prefix="/api/query", tags=["Query"])
app.include_router(dataset.router, prefix="/api/dataset", tags=["Dataset"])
app.include_router(export.router, prefix="/api/export", tags=["Export"])
app.include_router(history.router, prefix="/api/history", tags=["History"])

# Serve static frontend
try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except Exception:
    pass


@app.get("/", response_class=HTMLResponse)
async def root():
    return """
    <html><body style='font-family:monospace;background:#0d0f12;color:#e8eaf0;padding:40px'>
    <h2>🔬 DataLens AI API</h2>
    <p>Multi-agent natural language analytics platform</p>
    <p><a href='/docs' style='color:#1bab7f'>→ API Docs (Swagger)</a></p>
    <p><a href='/redoc' style='color:#3d8ef5'>→ API Docs (ReDoc)</a></p>
    </body></html>
    """


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
