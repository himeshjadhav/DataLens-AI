"""
Parser Agent — Stage 1
Converts natural language into structured query intent.
"""

import json

from config import settings
from utils.logger import setup_logger
from utils.llm_client import generate_response

logger = setup_logger(__name__)


class ParserAgent:

    def __init__(self):

        self.client = None

    async def parse(self, question: str) -> dict:

        prompt = f"""
You are an AI query parser.

Convert the user's analytics question into structured JSON.

Question:
{question}

Return JSON only.

Example format:
{{
    "intent": "top_n",
    "metric": "total_amount",
    "dimensions": ["region"],
    "filters": [],
    "limit": 10,
    "aggregation": "sum",
    "order_by": {{
        "field": "revenue",
        "direction": "desc"
    }}
}}
"""

        try:

            response = generate_response(prompt)

            response = (
                response.replace("```json", "")
                .replace("```", "")
                .strip()
            )

            parsed = json.loads(response)

            logger.info(
                f"Parsed intent: {parsed}"
            )

            return parsed

        except Exception as e:

            logger.warning(
                f"Parser failed: {e}, using fallback parser"
            )

            return self._fallback_parse(question)

    # ─────────────────────────────────────────────

    def _fallback_parse(
        self,
        question: str
    ) -> dict:

        q = question.lower()

        # ── DEFAULT ─────────────────────────

        parsed = {

            "intent": "aggregate",

            "metric": "total_amount",

            "dimensions": [],

            "filters": [],

            "limit": 10,

            "aggregation": "sum",

            "order_by": {

                "field": "revenue",

                "direction": "desc"
            }
        }

        # ── TOP / BEST ─────────────────────

        if (
            "top" in q
            or "best" in q
            or "highest" in q
            or "dominat" in q
        ):

            parsed["intent"] = "top_n"

        # ── LOWEST / WORST ─────────────────

        if (
            "lowest" in q
            or "worst" in q
            or "minimum" in q
            or "underperform" in q
        ):

            parsed["intent"] = "bottom_n"

            parsed["order_by"]["direction"] = "asc"

        # ── TREND ──────────────────────────

        if (
            "trend" in q
            or "growth" in q
            or "over time" in q
            or "monthly" in q
            or "daily" in q
        ):

            parsed["intent"] = "trend"

        # ── DISTRIBUTION ───────────────────

        if (
            "distribution" in q
            or "share" in q
            or "percentage" in q
            or "market share" in q
        ):

            parsed["intent"] = "distribution"

        # ── COMPARE ────────────────────────

        if "compare" in q:

            parsed["intent"] = "compare"

        # ── PRODUCT / CATEGORY / REGION ────────────────────────

        if (
            "top product" in q
            or "products by revenue" in q
            or "highest profit products" in q
            or "product" in q
        ):

            parsed["dimensions"] = [
                "product_name"
            ]

        elif (
            "category" in q
            or "revenue share by category" in q
        ):

            parsed["dimensions"] = [
                "product_category"
            ]

        elif "region" in q:

            parsed["dimensions"] = [
                "region"
            ]

        # ── CITY ───────────────────────────

        elif "city" in q:

            parsed["dimensions"] = [
                "city"
            ]

        # ── DATE ───────────────────────────

        elif (
            "month" in q
            or "date" in q
            or "daily" in q
        ):

            parsed["dimensions"] = [
                "order_date"
            ]

        # ── PROFIT ─────────────────────────

        if "profit" in q:

            parsed["metric"] = "profit"

            parsed["aggregation"] = "sum"

        # ── ORDERS ─────────────────────────

        if "order" in q:

            parsed["metric"] = "*"

            parsed["aggregation"] = "count"

        # ── REVENUE ────────────────────────

        if "revenue" in q:

            parsed["metric"] = "total_amount"

            parsed["aggregation"] = "sum"

        # ── AVERAGE ────────────────────────

        if "average" in q or "avg" in q:

            parsed["aggregation"] = "avg"

        # ── TOTAL ──────────────────────────

        if "total" in q:

            parsed["aggregation"] = "sum"

        logger.info(
            f"Fallback parsed intent: {parsed}"
        )

        return parsed