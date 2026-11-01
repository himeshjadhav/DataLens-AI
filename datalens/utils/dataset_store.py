"""
Dataset Store — In-memory DuckDB registry.

Handles CSV, Excel, JSON, and Parquet loading.
All datasets are stored as DuckDB tables for fast SQL execution.

Also provides dataset-aware categorical value resolution for
natural-language filters.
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

    # =========================================================
    # LOAD FILE
    # =========================================================

    def load_file(
        self,
        path: str,
        dataset_id: str,
        name: str
    ) -> dict:

        """
        Load dataset file and register it in DuckDB.
        """

        ext = Path(path).suffix.lower()

        logger.info(
            f"Loading dataset '{name}' ({ext}) as '{dataset_id}'"
        )

        # -----------------------------------------------------
        # LOAD FILE
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # NORMALIZE COLUMN NAMES
        # -----------------------------------------------------

        df.columns = [

            str(col)
            .strip()
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
            .replace("/", "_")

            for col in df.columns

        ]

        # -----------------------------------------------------
        # AUTO CONVERT NUMERIC TYPES
        # -----------------------------------------------------

        for col in df.columns:

            try:

                # Don't force conversion of columns that are
                # clearly textual categorical fields.

                if (
                    df[col].dtype == "object"
                    and df[col].dropna().empty
                ):
                    continue

                converted = pd.to_numeric(
                    df[col],
                    errors="coerce"
                )

                original_non_null = (
                    df[col]
                    .notna()
                    .sum()
                )

                converted_non_null = (
                    converted
                    .notna()
                    .sum()
                )

                # Convert only when essentially all existing
                # values can be represented numerically.

                if (
                    original_non_null > 0
                    and converted_non_null
                    == original_non_null
                ):

                    df[col] = converted

            except Exception:

                pass

        # -----------------------------------------------------
        # CONVERT DATES
        # -----------------------------------------------------

        for col in df.columns:

            if "date" in col.lower():

                try:

                    df[col] = pd.to_datetime(
                        df[col]
                    )

                except Exception:

                    pass

        # -----------------------------------------------------
        # CLEAN NULLS
        # -----------------------------------------------------

        df = df.fillna("")

        return self._register_df(
            df,
            dataset_id,
            name
        )

    # =========================================================
    # SAMPLE DATASET
    # =========================================================

    def load_sample(self):

        """
        Load default demo dataset.
        """

        import numpy as np
        import random

        from datetime import datetime, timedelta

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

        base_date = datetime(
            2025,
            1,
            1
        )

        rows = []

        for i in range(n):

            revenue = round(
                random.uniform(
                    1000,
                    50000
                ),
                2
            )

            cost = round(
                revenue
                * random.uniform(
                    0.4,
                    0.8
                ),
                2
            )

            rows.append({

                "order_id":
                    1000 + i,

                "product_name":
                    random.choice(
                        products
                    ),

                "region":
                    random.choice(
                        regions
                    ),

                "category":
                    random.choice(
                        categories
                    ),

                "revenue":
                    revenue,

                "quantity":
                    random.randint(
                        1,
                        10
                    ),

                "profit_margin":
                    round(
                        (
                            (
                                revenue
                                - cost
                            )
                            / revenue
                        )
                        * 100,
                        2
                    ),

                "order_date":
                    (
                        base_date
                        + timedelta(
                            days=random.randint(
                                0,
                                90
                            )
                        )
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

    # =========================================================
    # REGISTER DATAFRAME
    # =========================================================

    def _register_df(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        name: str
    ) -> dict:

        """
        Register DataFrame into DuckDB.
        """

        # If a dataset with the same ID is already registered
        # (e.g. re-uploading the same filename), close the old
        # connection first so it is not leaked.
        existing = self._datasets.get(
            dataset_id
        )

        if existing:

            old_con = existing.get("con")

            if old_con is not None:

                try:

                    old_con.close()

                except Exception:

                    pass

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

        schema_summary = (
            self._build_schema_summary(
                df,
                table_name
            )
        )

        meta = {

            "con": con,

            "table_name":
                table_name,

            "schema_summary":
                schema_summary,

            "name":
                name,

            "rows":
                len(df),

            "columns":
                len(df.columns),

            "df":
                df,
        }

        self._datasets[
            dataset_id
        ] = meta

        logger.info(
            f"Registered '{dataset_id}' "
            f"as table '{table_name}' "
            f"({len(df)} rows)"
        )

        return meta

    # =========================================================
    # BUILD SCHEMA SUMMARY
    # =========================================================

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
                f"{col} ({dtype}) "
                f"sample={sample}"
            )

        return "\n".join(parts)

    # =========================================================
    # RESOLVE CATEGORICAL VALUE
    # =========================================================

    def resolve_categorical_value(
        self,
        dataset_id: str,
        column: str,
        value: str
    ):
        """
        Resolve a natural-language filter value against
        the actual values present in the uploaded dataset.

        Examples:

            "Emergency" -> matching actual dataset value

            "severe" -> matching actual dataset value

        Returns:
            actual dataset value
            OR None when no safe match exists.
        """

        meta = self._datasets.get(
            dataset_id
        )

        if not meta:

            logger.warning(
                f"Dataset '{dataset_id}' "
                f"not found while resolving "
                f"'{column}={value}'"
            )

            return None

        df = meta.get("df")

        if df is None:

            return None

        # -----------------------------------------------------
        # CHECK COLUMN
        # -----------------------------------------------------

        if column not in df.columns:

            logger.warning(
                f"Column '{column}' "
                f"not found in dataset "
                f"'{dataset_id}'"
            )

            return None

        # -----------------------------------------------------
        # CLEAN INPUT
        # -----------------------------------------------------

        requested = str(
            value
        ).strip()

        if not requested:

            return None

        # -----------------------------------------------------
        # ACTUAL UNIQUE VALUES
        # -----------------------------------------------------

        series = df[column]

        unique_values = (
            series
            .dropna()
            .unique()
            .tolist()
        )

        if not unique_values:

            return None

        # -----------------------------------------------------
        # EXACT STRING MATCH
        # -----------------------------------------------------

        requested_lower = (
            requested.lower()
        )

        for actual in unique_values:

            actual_string = str(
                actual
            ).strip()

            if (
                actual_string.lower()
                == requested_lower
            ):

                logger.info(
                    f"Resolved filter: "
                    f"{column}='{value}' "
                    f"-> '{actual}'"
                )

                return actual

        # -----------------------------------------------------
        # CASE-INSENSITIVE CONTAINMENT
        # -----------------------------------------------------

        for actual in unique_values:

            actual_string = str(
                actual
            ).strip()
            actual_lower = (
                actual_string.lower()
            )

            if (
                requested_lower
                in actual_lower
                or actual_lower
                in requested_lower
            ):

                logger.info(
                    f"Resolved fuzzy filter: "
                    f"{column}='{value}' "
                    f"-> '{actual}'"
                )

                return actual

        # -----------------------------------------------------
        # NUMERIC INPUT
        # -----------------------------------------------------

        try:

            requested_numeric = float(
                requested
            )

            for actual in unique_values:

                try:

                    actual_numeric = float(
                        actual
                    )

                    if (
                        actual_numeric
                        == requested_numeric
                    ):

                        logger.info(
                            f"Resolved numeric filter: "
                            f"{column}='{value}' "
                            f"-> {actual}"
                        )

                        return actual

                except (
                    ValueError,
                    TypeError
                ):

                    continue

        except (
            ValueError,
            TypeError
        ):

            pass

        # -----------------------------------------------------
        # NO SAFE MATCH
        # -----------------------------------------------------

        logger.warning(
            f"Could not resolve filter "
            f"{column}='{value}'"
        )

        return None

    # =========================================================
    # GET CONNECTION
    # =========================================================

    def get_connection(
        self,
        dataset_id: str
    ) -> Optional[
        duckdb.DuckDBPyConnection
    ]:

        return (
            self._datasets
            .get(
                dataset_id,
                {}
            )
            .get("con")
        )

    # =========================================================
    # GET TABLE NAME
    # =========================================================

    def get_table_name(
        self,
        dataset_id: str
    ) -> str:

        return (
            self._datasets
            .get(
                dataset_id,
                {}
            )
            .get(
                "table_name",
                "sales"
            )
        )

    # =========================================================
    # GET SCHEMA
    # =========================================================

    def get_schema_summary(
        self,
        dataset_id: str
    ) -> str:

        return (
            self._datasets
            .get(
                dataset_id,
                {}
            )
            .get(
                "schema_summary",
                "No schema available"
            )
        )

    # =========================================================
    # GET META
    # =========================================================

    def get_meta(
        self,
        dataset_id: str
    ) -> Optional[dict]:

        return self._datasets.get(
            dataset_id
        )

    # =========================================================
    # DELETE DATASET
    # =========================================================

    def delete(
        self,
        dataset_id: str
    ) -> bool:

        """
        Remove a dataset from the registry and close its
        DuckDB connection (which frees the table and its
        in-memory data).

        Returns True if the dataset existed, False otherwise.
        """

        meta = self._datasets.pop(
            dataset_id,
            None
        )

        if meta is None:

            return False

        con = meta.get("con")

        if con is not None:

            try:

                con.close()

            except Exception:

                logger.exception(
                    f"Could not close DuckDB connection "
                    f"for '{dataset_id}'"
                )

        logger.info(
            f"Deleted dataset '{dataset_id}'"
        )

        return True

    # =========================================================
    # LIST DATASETS
    # =========================================================

    def list_datasets(
        self
    ) -> list[dict]:

        return [

            {
                "id": k,

                "name":
                    v["name"],

                "rows":
                    v["rows"],

                "columns":
                    v["columns"]

            }

            for k, v
            in self._datasets.items()

        ]

    # =========================================================
    # DATASET COUNT
    # =========================================================

    def count(
        self
    ) -> int:

        return len(
            self._datasets
        )