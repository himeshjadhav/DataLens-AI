"""
DataLens AI — Natural Language Analytics Platform
Main FastAPI application entry point
"""

from pathlib import Path
from contextlib import asynccontextmanager
import os

import uvicorn

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse

from api.routes import query, dataset, export, history, health
from utils.logger import setup_logger


logger = setup_logger(__name__)


# =====================================================
# APPLICATION LIFESPAN
# =====================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle manager."""

    logger.info(
        "🚀 DataLens AI Platform starting up..."
    )

    yield

    logger.info(
        "🛑 DataLens AI Platform shutting down..."
    )


# =====================================================
# FASTAPI APPLICATION
# =====================================================

app = FastAPI(
    title="DataLens AI",
    description=(
        "Natural Language Analytics Platform "
        "with Multi-Agent LangChain Architecture"
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# =====================================================
# CORS
# =====================================================

# Set DATALENS_CORS_ORIGINS to a comma-separated list when deploying the
# frontend on origins other than the local Vite development servers.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "DATALENS_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================================================
# API ROUTERS
# =====================================================

app.include_router(
    health.router,
    prefix="/api",
    tags=["Health"]
)

app.include_router(
    query.router,
    prefix="/api/query",
    tags=["Query"]
)

app.include_router(
    dataset.router,
    prefix="/api/dataset",
    tags=["Dataset"]
)

app.include_router(
    export.router,
    prefix="/api/export",
    tags=["Export"]
)

app.include_router(
    history.router,
    prefix="/api/history",
    tags=["History"]
)


# =====================================================
# PDF REPORT DOWNLOAD
# =====================================================

REPORTS_DIR = Path("reports")


@app.get(
    "/api/reports/{filename}",
    tags=["Reports"]
)
async def download_report(filename: str):
    """
    Download a generated DataLens PDF report.

    The filename is sanitized using Path.name to prevent
    directory traversal outside the reports directory.
    """

    # -------------------------------------------------
    # SECURITY
    # -------------------------------------------------

    safe_filename = Path(filename).name

    # -------------------------------------------------
    # REPORT PATH
    # -------------------------------------------------

    report_path = REPORTS_DIR / safe_filename

    # -------------------------------------------------
    # CHECK REPORT EXISTS
    # -------------------------------------------------

    if report_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="Report not found.")

    reports_root = REPORTS_DIR.resolve()
    resolved_report_path = report_path.resolve()
    if (
        resolved_report_path.parent != reports_root
        or not resolved_report_path.is_file()
    ):
        raise HTTPException(status_code=404, detail="Report not found.")

    # -------------------------------------------------
    # RETURN PDF
    # -------------------------------------------------

    logger.info(
        f"Serving PDF report: {safe_filename}"
    )

    return FileResponse(
        path=str(resolved_report_path),
        media_type="application/pdf",
        filename=safe_filename,
    )


# =====================================================
# STATIC FRONTEND
# =====================================================

STATIC_DIR = Path(__file__).resolve().parent / "static"
if STATIC_DIR.is_dir():
    app.mount(
        "/static",
        StaticFiles(
            directory=str(STATIC_DIR)
        ),
        name="static"
    )
else:
    logger.info(
        "Static assets are not mounted because the static directory is absent: %s",
        STATIC_DIR,
    )


# =====================================================
# ROOT ENDPOINT
# =====================================================

@app.get(
    "/",
    response_class=HTMLResponse
)
async def root():

    return """
    <html>

    <body
        style="
            font-family: monospace;
            background: #0d0f12;
            color: #e8eaf0;
            padding: 40px;
        "
    >

        <h2>🔬 DataLens AI API</h2>

        <p>
            Multi-agent natural language analytics platform
        </p>

        <p>
            <a
                href="/docs"
                style="color:#1bab7f"
            >
                → API Docs (Swagger)
            </a>
        </p>

        <p>
            <a
                href="/redoc"
                style="color:#3d8ef5"
            >
                → API Docs (ReDoc)
            </a>
        </p>

    </body>

    </html>
    """


# =====================================================
# DEVELOPMENT SERVER
# =====================================================

if __name__ == "__main__":

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
