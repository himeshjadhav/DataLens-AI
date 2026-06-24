# agents/schema_agent.py

from utils.logger import setup_logger

logger = setup_logger(__name__)


class SchemaAgent:

    def analyze(self, columns: list[str]) -> dict:

        cols = [c.lower() for c in columns]

        schema = {

            "date_column": None,
            "revenue_column": None,
            "profit_column": None,
            "product_column": None,
            "category_column": None,
            "region_column": None,
            "customer_column": None,
            "quantity_column": None,
        }

        for col in cols:

            # ── DATE DETECTION ─────────────────────

            if col == "order_date":

                schema["date_column"] = col

            elif (
                "date" in col
                and schema["date_column"] is None
            ):

                schema["date_column"] = col

            # ── REVENUE DETECTION ─────────────────

            elif col in [
                "sales",
                "revenue",
                "total_amount"
            ]:

                schema["revenue_column"] = col

            # ── PROFIT DETECTION ──────────────────

            elif "profit" in col:

                schema["profit_column"] = col

            # ── PRODUCT DETECTION ─────────────────

            elif col in [
                "product_name",
                "product"
            ]:

                schema["product_column"] = col

            # ── CATEGORY DETECTION ────────────────

            elif col in [
                "category",
                "product_category",
                "sub_category"
            ]:

                schema["category_column"] = col

            # ── REGION DETECTION ──────────────────

            elif "region" in col:

                schema["region_column"] = col

            # ── CUSTOMER DETECTION ────────────────

            elif "customer" in col:

                schema["customer_column"] = col

            # ── QUANTITY DETECTION ────────────────

            elif "quantity" in col:

                schema["quantity_column"] = col

        logger.info(
            f"Schema detected: {schema}"
        )

        return schema