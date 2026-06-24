"""History routes"""
from fastapi import APIRouter
from utils.history_store import HistoryStore

router = APIRouter()
history = HistoryStore()

@router.get("/list")
async def get_history(limit: int = 50):
    return {"history": history.list(limit)}

@router.delete("/clear")
async def clear_history():
    history.clear()
    return {"message": "History cleared"}
