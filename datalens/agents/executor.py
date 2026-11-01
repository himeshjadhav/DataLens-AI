"""
Query Executor — Stage 3
Executes SQL against DuckDB and returns a pandas DataFrame.
"""

import asyncio
import threading

import pandas as pd
from agents.sql_validator import SQLValidator
from utils.logger import setup_logger
from utils.dataset_store import DatasetStore

logger = setup_logger(__name__)
store = DatasetStore()


class QueryExecutor:
    def __init__(self):
        self.validator = SQLValidator()
        self._dataset_locks = {}
        self._dataset_locks_guard = threading.Lock()

    async def run_sql(self, sql: str, dataset_id: str) -> pd.DataFrame:
        # Keep the executor safe even if a caller bypasses SQLGeneratorAgent.
        # The validator is dataset-agnostic and enforces read-only bounded SQL.
        validated_sql = self.validator.validate(sql)
        return await asyncio.to_thread(
            self._run_sql_sync,
            validated_sql,
            dataset_id,
        )

    def _lock_for_dataset(self, dataset_id: str) -> threading.Lock:
        key = str(dataset_id)
        with self._dataset_locks_guard:
            lock = self._dataset_locks.get(key)
            if lock is None:
                lock = threading.Lock()
                self._dataset_locks[key] = lock
            return lock

    def _run_sql_sync(self, sql: str, dataset_id: str) -> pd.DataFrame:
        # DatasetStore exposes one connection per dataset. Serialize its use
        # while running blocking DuckDB work on a worker thread.
        with self._lock_for_dataset(dataset_id):
            con = store.get_connection(dataset_id)
            if con is None:
                raise ValueError(
                    f"Dataset '{dataset_id}' not loaded. Upload it first."
                )

            try:
                df = con.execute(sql).df()
                logger.info(
                    "Executed SQL for dataset %s → %s rows, %s cols",
                    dataset_id,
                    len(df),
                    len(df.columns),
                )
                return df
            except Exception as exc:
                # Do not log SQL or exception text; both can contain user data.
                logger.error(
                    "SQL execution failed for dataset %s (%s)",
                    dataset_id,
                    type(exc).__name__,
                )
                raise
