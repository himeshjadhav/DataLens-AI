"""
Query Executor — Stage 3
Executes SQL against DuckDB and returns a pandas DataFrame.
"""

import pandas as pd
from utils.logger import setup_logger
from utils.dataset_store import DatasetStore

logger = setup_logger(__name__)
store = DatasetStore()


class QueryExecutor:
    async def run_sql(self, sql: str, dataset_id: str) -> pd.DataFrame:
        con = store.get_connection(dataset_id)
        if con is None:
            raise ValueError(f"Dataset '{dataset_id}' not loaded. Upload it first.")
        try:
            df = con.execute(sql).df()
            logger.info(f"Executed SQL → {len(df)} rows, {len(df.columns)} cols")
            return df
        except Exception as e:
            logger.error(f"SQL execution failed: {e}\nSQL: {sql}")
            raise
