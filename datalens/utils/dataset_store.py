"""
Dataset Store — In-memory DuckDB registry.
Handles CSV, Excel, JSON, and Parquet loading.
All datasets are stored as DuckDB tables for fast SQL execution.
"""

import duckdb
import pandas as pd
from pathlib import Path
from typing import Optional
from utils.logger import setup_logger

logger = setup_logger(__name__)


class DatasetStore:
    """Singleton in-memory dataset registry backed by DuckDB."""

    _instance = None

    _datasets: dict = {}

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

        return cls._instance

    # ─────────────────────────────────────────────

    def load_file(
        self,
        path: str,
        dataset_id: str,
        name: str
    ) -> dict:

        """
        Load dataset file and register in DuckDB.
        """

        ext = Path(path).suffix.lower()

        logger.info(
            f"Loading dataset '{name}' ({ext}) as '{dataset_id}'"
        )

        # ── LOAD FILE ───────────────────────────

        if ext == ".csv":

            df = pd.read_csv(path)

        elif ext in [".xlsx", ".xls"]:

            df = pd.read_excel(path)

        elif ext == ".json":

            df = pd.read_json(path)

        elif ext == ".parquet":

            df = pd.read_parquet(path)

        else:

            raise ValueError(
                f"Unsupported file type: {ext}"
            )
    
        # ── NORMALIZE COLUMN NAMES ─────────────

        df.columns = [

            str(col)
            .strip()
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
            .replace("/", "_")

            for col in df.columns
        ]

        # ── AUTO CONVERT NUMERIC TYPES ─────────

        for col in df.columns:

            try:

                converted = pd.to_numeric(
                    df[col]
                )

                # Only replace if conversion worked
                if converted.notnull().sum() > 0:

                    df[col] = converted

            except Exception:
                pass

        # ── CONVERT DATES ──────────────────────

        for col in df.columns:

            if "date" in col.lower():

                try:

                    df[col] = pd.to_datetime(
                        df[col]
                    )

                except Exception:
                    pass

        # ── CLEAN NULLS ────────────────────────

        df = df.fillna("")

        return self._register_df(
            df,
            dataset_id,
            name
        )

    # ─────────────────────────────────────────────

    def load_sample(self):

        """
        Load default demo dataset.
        """

        import numpy as np

        from datetime import datetime, timedelta

        import random

        random.seed(42)

        np.random.seed(42)

        products = [
            "Laptop",
            "Tablet",
            "Monitor",
            "Desk",
            "Printer",
            "Keyboard",
            "Mouse",
            "Headphones"
        ]

        regions = [
            "North",
            "South",
            "East",
            "West"
        ]

        categories = [
            "Electronics",
            "Furniture"
        ]

        n = 500

        base_date = datetime(2025, 1, 1)

        rows = []

        for i in range(n):

            revenue = round(
                random.uniform(1000, 50000),
                2
            )

            cost = round(
                revenue * random.uniform(0.4, 0.8),
                2
            )

            rows.append({

                "order_id": 1000 + i,

                "product_name": random.choice(products),

                "region": random.choice(regions),

                "category": random.choice(categories),

                "revenue": revenue,

                "quantity": random.randint(1, 10),

                "profit_margin": round(
                    ((revenue - cost) / revenue) * 100,
                    2
                ),

                "order_date": (
                    base_date +
                    timedelta(days=random.randint(0, 90))
                ).date()
            })

        df = pd.DataFrame(rows)

        self._register_df(
            df,
            "sales_data",
            "sales_data.csv"
        )

        logger.info(
            "Sample dataset loaded successfully"
        )

    # ─────────────────────────────────────────────

    def _register_df(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        name: str
    ) -> dict:

        """
        Register DataFrame into DuckDB.
        """

        con = duckdb.connect(
            database=":memory:"
        )

        table_name = (
            f"ds_{dataset_id}"
            .replace("-", "_")
            .replace(".", "_")
        )

        con.register(
            table_name,
            df
        )

        con.execute(
            f"""
            CREATE TABLE {table_name}
            AS SELECT * FROM {table_name}
            """
        )

        schema_summary = self._build_schema_summary(
            df,
            table_name
        )

        meta = {

            "con": con,

            "table_name": table_name,

            "schema_summary": schema_summary,

            "name": name,

            "rows": len(df),

            "columns": len(df.columns),

            "df": df,
        }

        self._datasets[dataset_id] = meta

        logger.info(
            f"Registered '{dataset_id}' as table '{table_name}' ({len(df)} rows)"
        )

        return meta

    # ─────────────────────────────────────────────

    def _build_schema_summary(
        self,
        df: pd.DataFrame,
        table_name: str
    ) -> str:

        parts = [
            f"table: {table_name}"
        ]

        for col in df.columns:

            dtype = str(
                df[col].dtype
            )

            sample = (
                df[col]
                .dropna()
                .head(3)
                .tolist()
            )

            parts.append(
                f"{col} ({dtype}) sample={sample}"
            )

        return "\n".join(parts)

    # ─────────────────────────────────────────────

    def get_connection(
        self,
        dataset_id: str
    ) -> Optional[duckdb.DuckDBPyConnection]:

        return (
            self._datasets
            .get(dataset_id, {})
            .get("con")
        )

    def get_table_name(
        self,
        dataset_id: str
    ) -> str:

        return (
            self._datasets
            .get(dataset_id, {})
            .get("table_name", "sales")
        )

    def get_schema_summary(
        self,
        dataset_id: str
    ) -> str:

        return (
            self._datasets
            .get(dataset_id, {})
            .get(
                "schema_summary",
                "No schema available"
            )
        )

    def get_meta(
        self,
        dataset_id: str
    ) -> Optional[dict]:

        return self._datasets.get(
            dataset_id
        )

    def list_datasets(self) -> list[dict]:

        return [

            {
                "id": k,
                "name": v["name"],
                "rows": v["rows"],
                "columns": v["columns"]
            }

            for k, v in self._datasets.items()
        ]

    def count(self) -> int:

        return len(self._datasets)