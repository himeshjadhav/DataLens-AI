"""
SQL Generator Agent — Stage 2
Generates executable DuckDB SQL from natural language intent.
"""

import json
import re

from config import settings
from utils.logger import setup_logger
from utils.dataset_store import DatasetStore
from utils.llm_client import generate_response

logger = setup_logger(__name__)

store = DatasetStore()


class SQLGeneratorAgent:

    def __init__(self):

        self.client = None

    async def generate(
        self,
        question: str,
        parsed_intent: dict,
        dataset_id: str,
        schema
    ) -> str:

        schema_summary = store.get_schema_summary(
            dataset_id
        )

        table_name = store.get_table_name(
            dataset_id
        )

        prompt = f"""
You are an expert DuckDB SQL generator.

Table name:
{table_name}

Schema:
{schema}

Parsed intent:
{json.dumps(parsed_intent)}

User Question:
{question}

Rules:
- Generate ONLY valid DuckDB SQL
- Use table name: {table_name}
- Use DuckDB syntax
- Never use LIMIT greater than 100
- Never leave ORDER BY incomplete
- Never end query with semicolon
- No markdown
- No explanations
- No backticks
- Only SQL output
"""

        try:

            sql = generate_response(prompt)

            sql = (
                sql.replace("```sql", "")
                .replace("```", "")
                .strip()
            )

            # ── REMOVE TRAILING SEMICOLONS ─────────

            sql = sql.rstrip(";")

            sql_upper = sql.upper()

            # ── FIX INCOMPLETE ORDER BY ─────────

            if sql_upper.endswith("ORDER BY"):

                logger.warning(
                    "Incomplete ORDER BY detected"
                )

                sql = self._template_sql(
                    parsed_intent,
                    table_name
                )

            # ── FIX EXCESSIVE LIMITS ─────────

            if (
                parsed_intent.get("intent") in
                [
                    "compare",
                    "distribution",
                    "top_n",
                    "bottom_n"
                ]
            ):

                limit_value = parsed_intent.get(
                    "limit",
                    10
                )

                sql = re.sub(
                    r"LIMIT\s+\d+",
                    f"LIMIT {limit_value}",
                    sql,
                    flags=re.IGNORECASE
                )

                if "LIMIT" not in sql.upper():

                    sql += f"\nLIMIT {limit_value}"

            else:

                if "LIMIT" not in sql_upper:

                    sql += "\nLIMIT 100"

            logger.info(
                f"SQL generated: {sql[:120]}"
            )

            return sql

        except Exception as e:

            logger.warning(
                f"SQL generation failed: {e}, using template fallback"
            )

            return self._template_sql(
                parsed_intent,
                table_name
            )

    # ───────────────── TEMPLATE SQL ─────────────────

    def _template_sql(
        self,
        intent: dict,
        table: str
    ) -> str:

        metric = intent.get(
            "metric",
            "revenue"
        )

        aggregation = intent.get(
            "aggregation",
            "sum"
        ).upper()

        dimensions = intent.get(
            "dimensions",
            ["product_name"]
        )

        dimension = dimensions[0]

        limit = intent.get(
            "limit",
            10
        )

        order_dir = (
            intent.get("order_by", {})
            .get("direction", "DESC")
            .upper()
        )

        intent_type = intent.get(
            "intent",
            "aggregate"
        )

        # ── COUNT QUERIES ─────────────────

        if aggregation == "COUNT":

            metric_sql = "COUNT(*)"

            alias = "total_orders"

        else:

            metric_sql = (
                f"{aggregation}({metric})"
            )

            alias = (
                f"{aggregation.lower()}_{metric}"
            )

        # ── TREND QUERIES ─────────────────

        if intent_type == "trend":

            return f"""
SELECT
    order_date,
    {metric_sql} AS {alias}
FROM {table}
GROUP BY order_date
ORDER BY order_date ASC
LIMIT 100
""".strip()

        # ── DISTRIBUTION QUERIES ─────────────────

        if intent_type == "distribution":

            return f"""
SELECT
    {dimension},
    {metric_sql} AS {alias}
FROM {table}
GROUP BY {dimension}
ORDER BY {alias} DESC
LIMIT {limit}
""".strip()

        # ── COMPARISON QUERIES ─────────────────

        if intent_type == "compare":

            return f"""
SELECT
    {dimension},
    {metric_sql} AS {alias}
FROM {table}
GROUP BY {dimension}
ORDER BY {alias} DESC
LIMIT {limit}
""".strip()

        # ── BOTTOM N QUERIES ─────────────────

        if intent_type == "bottom_n":

            return f"""
SELECT
    {dimension},
    {metric_sql} AS {alias}
FROM {table}
GROUP BY {dimension}
ORDER BY {alias} ASC
LIMIT {limit}
""".strip()

        # ── DEFAULT / TOP N ─────────────────

        return f"""
SELECT
    {dimension},
    {metric_sql} AS {alias}
FROM {table}
GROUP BY {dimension}
ORDER BY {alias} {order_dir}
LIMIT {limit}
""".strip()