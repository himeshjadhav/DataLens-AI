"""In-memory query history store."""
from typing import Optional
from datetime import datetime

class HistoryStore:
    _instance = None
    _history: list = []

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def add(self, response):
        self._history.insert(0, {
            "query_id": response.query_id,
            "question": response.question,
            "dataset_id": response.dataset_id,
            "total_ms": response.agent_trace.total_ms,
            "has_chart": response.chart_data is not None,
            "has_table": response.table is not None,
            "table": (response.table.model_dump() if hasattr(response.table, "model_dump") else response.table) if response.table else None,
            "created_at": datetime.utcnow().isoformat(),
        })
        if len(self._history) > 500:
            self._history = self._history[:500]

    def list(self, limit: int = 50) -> list:
        return self._history[:limit]

    def get(self, query_id: str) -> Optional[dict]:
        return next((h for h in self._history if h["query_id"] == query_id), None)

    def clear(self):
        self._history.clear()
