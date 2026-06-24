"""Dataset routes — upload, schema, list"""
import os, shutil
from fastapi import APIRouter, UploadFile, File, HTTPException
from schemas import DatasetSchema, DatasetUploadResponse, ColumnInfo, DatasetStats
from utils.dataset_store import DatasetStore
from utils.logger import setup_logger
from config import settings
import pandas as pd

router = APIRouter()
store = DatasetStore()
logger = setup_logger(__name__)

@router.post("/upload", response_model=DatasetUploadResponse)
async def upload_dataset(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in settings.allowed_extensions:
        raise HTTPException(400, f"Unsupported type: {ext}")
    os.makedirs(settings.upload_dir, exist_ok=True)
    save_path = os.path.join(settings.upload_dir, file.filename)
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    dataset_id = os.path.splitext(file.filename)[0].replace(" ","_")
    try:
        meta = store.load_file(save_path, dataset_id, file.filename)
        return DatasetUploadResponse(dataset_id=dataset_id, name=file.filename,
                                      rows=meta["rows"], columns=meta["columns"])
    except Exception as e:
        raise HTTPException(500, f"Failed to load dataset: {e}")

@router.get("/schema/{dataset_id}", response_model=DatasetSchema)
async def get_schema(dataset_id: str):
    meta = store.get_meta(dataset_id)
    if not meta:
        raise HTTPException(404, f"Dataset '{dataset_id}' not found")
    df: pd.DataFrame = meta["df"]
    columns = [ColumnInfo(name=col, dtype=str(df[col].dtype),
        non_null_pct=round(df[col].notna().mean()*100,1),
        unique_count=df[col].nunique(),
        sample_values=[str(v) for v in df[col].dropna().head(3).tolist()])
        for col in df.columns]
    numeric_stats = {col: DatasetStats(
        min=round(float(df[col].min()),2), max=round(float(df[col].max()),2),
        mean=round(float(df[col].mean()),2), std=round(float(df[col].std()),2),
        median=round(float(df[col].median()),2))
        for col in df.select_dtypes(include=["number"]).columns}
    return DatasetSchema(dataset_id=dataset_id, name=meta["name"],
        rows=meta["rows"], columns=meta["columns"],
        schema=columns, numeric_stats=numeric_stats)

@router.get("/list")
async def list_datasets():
    return {"datasets": store.list_datasets()}
