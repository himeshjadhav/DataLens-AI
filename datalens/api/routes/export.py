"""Export routes — CSV, Excel, JSON, Parquet"""
import io
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from schemas import ExportRequest
from utils.history_store import HistoryStore
import pandas as pd

router = APIRouter()
history = HistoryStore()

@router.post("/download")
async def export_results(req: ExportRequest):
    record = history.get(req.query_id)
    if not record or not record.get("table"):
        raise HTTPException(404, "No table data found for this query ID")
    table = record["table"]
    df = pd.DataFrame(table["rows"], columns=table["headers"])
    if req.format == "csv":
        buf = io.StringIO(); df.to_csv(buf, index=False)
        return StreamingResponse(io.BytesIO(buf.getvalue().encode()), media_type="text/csv",
            headers={"Content-Disposition":"attachment; filename=results.csv"})
    elif req.format == "excel":
        buf = io.BytesIO(); df.to_excel(buf, index=False, engine="openpyxl"); buf.seek(0)
        return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition":"attachment; filename=results.xlsx"})
    elif req.format == "json":
        return StreamingResponse(io.BytesIO(df.to_json(orient="records").encode()), media_type="application/json",
            headers={"Content-Disposition":"attachment; filename=results.json"})
    elif req.format == "parquet":
        buf = io.BytesIO(); df.to_parquet(buf, index=False); buf.seek(0)
        return StreamingResponse(buf, media_type="application/octet-stream",
            headers={"Content-Disposition":"attachment; filename=results.parquet"})
    raise HTTPException(400, f"Unsupported format: {req.format}")
