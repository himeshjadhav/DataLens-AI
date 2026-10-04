"""
DataLens AI — Natural Language Analytics Platform
Main FastAPI application entry point
"""

from pathlib import Path
from contextlib import asynccontextmanager

import uvicorn

from fastapi import FastAPI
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

    logger.info(
        "✅ Multi-agent pipeline ready"
    )

    logger.info(
        "✅ DuckDB in-memory engine initialized"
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

# Allow frontend development server to communicate
# with the FastAPI backend.

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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

    if not report_path.exists():

        return {
            "success": False,
            "message": "Report not found."
        }

    if not report_path.is_file():

        return {
            "success": False,
            "message": "Invalid report file."
        }

    # -------------------------------------------------
    # RETURN PDF
    # -------------------------------------------------

    logger.info(
        f"Serving PDF report: {safe_filename}"
    )

    return FileResponse(
        path=str(report_path),
        media_type="application/pdf",
        filename=safe_filename,
    )


# =====================================================
# STATIC FRONTEND
# =====================================================

try:

    app.mount(
        "/static",
        StaticFiles(
            directory="static"
        ),
        name="static"
    )

except Exception:

    pass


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