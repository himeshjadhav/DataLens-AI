"""Query route — POST /api/query/run"""

from fastapi import APIRouter, HTTPException

from fastapi.encoders import jsonable_encoder

from fastapi.responses import JSONResponse

from schemas import QueryRequest

from agents.pipeline import AnalyticsPipeline
from utils.history_store import HistoryStore


router = APIRouter()

pipeline = AnalyticsPipeline()
history = HistoryStore()


@router.post("/run")
async def run_query(request: QueryRequest):

    if not request.question.strip():

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    try:

        result = await pipeline.run(request)

        if not result.error:
            history.add(result)

        return JSONResponse(
            content=jsonable_encoder(result)
        )

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
