"""Dataset routes — upload, schema, preview, list, delete."""

import json
import os
import shutil

import pandas as pd
from fastapi import APIRouter, UploadFile, File, HTTPException, Query

from schemas import (
    DatasetSchema,
    DatasetUploadResponse,
    ColumnInfo,
    DatasetStats,
)
from utils.dataset_store import DatasetStore
from utils.logger import setup_logger
from config import settings


router = APIRouter()
store = DatasetStore()
logger = setup_logger(__name__)


# =====================================================
# UPLOAD DATASET
# =====================================================

@router.post("/upload", response_model=DatasetUploadResponse)
async def upload_dataset(file: UploadFile = File(...)):
    # Strip any directory parts from the client-supplied filename
    # (prevents path traversal such as "../../x.csv").
    safe_name = os.path.basename(file.filename or "")
    ext = os.path.splitext(safe_name)[1].lower()

    if not safe_name:
        raise HTTPException(status_code=400, detail="Missing filename")

    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported type: {ext}",
        )

    os.makedirs(settings.upload_dir, exist_ok=True)

    save_path = os.path.join(settings.upload_dir, safe_name)

    try:
        with open(save_path, "wb") as f:
            shutil.copyfileobj(file.file, f)

        dataset_id = os.path.splitext(safe_name)[0].replace(" ", "_")

        meta = store.load_file(
            save_path,
            dataset_id,
            safe_name,
        )

        return DatasetUploadResponse(
            dataset_id=dataset_id,
            name=safe_name,
            rows=meta["rows"],
            columns=meta["columns"],
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Dataset upload failed")

        raise HTTPException(
            status_code=500,
            detail=f"Failed to load dataset: {e}",
        )

    finally:
        await file.close()


# =====================================================
# GET DATASET SCHEMA
# =====================================================

@router.get("/schema/{dataset_id}", response_model=DatasetSchema)
async def get_schema(dataset_id: str):
    meta = store.get_meta(dataset_id)

    if not meta:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset '{dataset_id}' not found",
        )

    df: pd.DataFrame = meta["df"]

    columns = [
        ColumnInfo(
            name=str(col),
            dtype=str(df[col].dtype),
            non_null_pct=round(
                df[col].notna().mean() * 100, 1
            ),
            unique_count=int(df[col].nunique()),
            sample_values=[
                str(value)
                for value in df[col].dropna().head(3).tolist()
            ],
        )
        for col in df.columns
    ]

    numeric_stats = {}

    for col in df.select_dtypes(include=["number"]).columns:
        series = df[col]

        numeric_stats[col] = DatasetStats(
            min=round(float(series.min()), 2),
            max=round(float(series.max()), 2),
            mean=round(float(series.mean()), 2),
            std=round(float(series.std()), 2),
            median=round(float(series.median()), 2),
        )

    return DatasetSchema(
        dataset_id=dataset_id,
        name=meta["name"],
        rows=meta["rows"],
        columns=meta["columns"],
        column_schema=columns,
        numeric_stats=numeric_stats,
    )


# =====================================================
# PREVIEW DATASET
# =====================================================

@router.get("/preview/{dataset_id}")
async def preview_dataset(
    dataset_id: str,
    limit: int = Query(default=100, ge=1, le=500),
):
    """
    Return the first N rows of a registered dataset.

    The preview uses the existing DatasetStore DataFrame.
    It does not expose the uploaded file path.
    """

    meta = store.get_meta(dataset_id)

    if not meta:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset '{dataset_id}' not found",
        )

    df: pd.DataFrame = meta["df"]

    preview_df = df.head(limit)

    # Convert NaN, NaT, and other supported values to JSON-safe data.
    rows = json.loads(
        preview_df.to_json(
            orient="records",
            date_format="iso",
        )
    )

    return {
        "dataset_id": dataset_id,
        "name": meta["name"],
        "total_rows": int(meta["rows"]),
        "total_columns": int(meta["columns"]),
        "columns": [str(col) for col in df.columns],
        "rows": rows,
        "preview_limit": limit,
    }


# =====================================================
# LIST DATASETS
# =====================================================

@router.get("/list")
async def list_datasets():
    return {
        "datasets": store.list_datasets()
    }


# =====================================================
# DELETE DATASET
# =====================================================

@router.delete("/{dataset_id}")
async def delete_dataset(dataset_id: str):
    meta = store.get_meta(dataset_id)

    if not meta:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset '{dataset_id}' not found",
        )

    # Remove from the in-memory store first so API state stays consistent.
    store.delete(dataset_id)

    # Remove the uploaded file, only if it lives inside upload_dir.
    try:
        filename = os.path.basename(str(meta.get("name", "")))
        upload_root = os.path.abspath(settings.upload_dir)
        file_path = os.path.abspath(os.path.join(upload_root, filename))

        if (
            filename
            and os.path.commonpath([upload_root, file_path]) == upload_root
            and os.path.isfile(file_path)
        ):
            os.remove(file_path)
    except OSError:
        logger.exception(
            "Dataset '%s' removed from store, but deleting its file failed",
            dataset_id,
        )

    return {"deleted": dataset_id}
