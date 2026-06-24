"""Simple in-memory query result cache."""
import hashlib, json
from typing import Optional

class QueryCache:
    def __init__(self, max_size: int = 200):
        self._store: dict = {}
        self._max = max_size

    def _key(self, question: str, dataset_id: str) -> str:
        raw = f"{dataset_id}::{question.lower().strip()}"
        return hashlib.md5(raw.encode()).hexdigest()

    def get(self, question: str, dataset_id: str):
        return self._store.get(self._key(question, dataset_id))

    def set(self, question: str, dataset_id: str, response):
        if len(self._store) >= self._max:
            oldest = next(iter(self._store))
            del self._store[oldest]
        self._store[self._key(question, dataset_id)] = response

    def clear(self):
        self._store.clear()

    def size(self) -> int:
        return len(self._store)
