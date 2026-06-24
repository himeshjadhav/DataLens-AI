"""
Visualization Planner Agent — Stage 4
Creates charts, summaries, stats, and visualization metadata.
"""

import math
import pandas as pd

from config import settings
from utils.logger import setup_logger
from utils.llm_client import generate_response

logger = setup_logger(__name__)


class VizPlannerAgent:

    def __init__(self):

        self.client = None

    async def plan(
        self,
        question: str,
        sql: str,
        df: pd.DataFrame,
        parsed_intent: dict
    ) -> dict:

        if df is None or df.empty:

            return {

                "answer":
                    "No data found for this query.",

                "chart_title":
                    "No Results",

                "chart_data": {

                    "labels": [],

                    "values": [],

                    "dataset_label": "",

                    "chart_type": "bar"
                },

                "stats": [],

                "table": {

                    "headers": [],

                    "rows": []
                },

                "sql": sql
            }

        # ───────────────── DETECT CHART ─────────────────

        chart_type = self._detect_chart_type(
            question,
            parsed_intent
        )

        # ───────────────── BUILD CHART ─────────────────

        chart_data = self._build_chart_data(
            df,
            chart_type,
            parsed_intent
        )

        # ───────────────── GENERATE SUMMARY ─────────────────

        summary = await self._generate_summary(
            question,
            df
        )

        # ───────────────── GENERATE STATS ─────────────────

        stats = self._generate_stats(df)

        # ───────────────── TABLE FORMAT ─────────────────

        table = {

            "headers":
                df.columns.tolist(),

            "rows":
                df.values.tolist()
        }

        return {

            "answer": summary,

            "chart_title":
                "Analytics Visualization",

            "chart_data":
                chart_data,

            "stats":
                stats,

            "table":
                table,

            "sql":
                sql
        }

    # ───────────────── CHART TYPE ─────────────────

    def _detect_chart_type(
        self,
        question: str,
        parsed_intent: dict
    ) -> str:

        question_lower = question.lower()

        intent = parsed_intent.get(
            "intent",
            "aggregate"
        )

        metric = parsed_intent.get(
            "metric",
            ""
        ).lower()

        # ── LINE CHART ─────────────────

        if (

            "trend" in question_lower
            or "monthly" in question_lower
            or "daily" in question_lower
            or "over time" in question_lower
            or "growth" in question_lower
            or intent == "trend"

        ):

            return "line"

        # ── PIE CHART ─────────────────

        if (

            "distribution" in question_lower
            or "share" in question_lower
            or "percentage" in question_lower
            or "market share" in question_lower
            or intent == "distribution"

        ):

            return "pie"

        # ── BAR CHART ─────────────────

        if intent in [

            "compare",
            "top_n",
            "bottom_n"

        ]:

            return "bar"

        return "bar"

    # ───────────────── BUILD CHART DATA ─────────────────

    def _build_chart_data(
        self,
        df: pd.DataFrame,
        chart_type: str,
        parsed_intent: dict
    ):

        if df.empty:

            return {

                "labels": [],

                "values": [],

                "dataset_label": "",

                "chart_type": chart_type
            }

        # ───────────────── FIND LABEL COLUMN ─────────────────

        label_col = None

        for col in df.columns:

            if df[col].dtype == "object":

                label_col = col
                break

        if label_col is None:

            label_col = df.columns[0]

        # ───────────────── FIND VALUE COLUMN ─────────────────

        numeric_cols = df.select_dtypes(
            include=["number"]
        ).columns.tolist()

        if not numeric_cols:

            return {

                "labels": [],

                "values": [],

                "dataset_label": "",

                "chart_type": chart_type
            }

        value_col = numeric_cols[0]

        # ───────────────── BUILD LABELS ─────────────────

        labels = []

        for item in df[label_col]:

            labels.append(
                str(item)
            )

        # ───────────────── BUILD VALUES ─────────────────

        values = []

        for value in df[value_col]:

            try:

                if pd.isna(value):

                    values.append(0)

                elif math.isinf(value):

                    values.append(0)

                else:

                    values.append(
                        round(
                            float(value),
                            2
                        )
                    )

            except Exception:

                values.append(0)

        # ───────────────── PIE CHART LIMIT ─────────────────

        if chart_type == "pie":

            labels = labels[:8]
            values = values[:8]

        return {

            "labels": labels,

            "values": values,

            "dataset_label":
                value_col,

            "chart_type":
                chart_type
        }

    # ───────────────── SUMMARY ─────────────────

    async def _generate_summary(
        self,
        question: str,
        df: pd.DataFrame
    ) -> str:

        if df.empty:

            return "No data found."

        preview = df.head(5).to_string()

        prompt = f"""
You are an expert business data analyst.

Question:
{question}

Data Preview:
{preview}

Generate:
- A concise business insight
- Mention trends or top performers
- Maximum 3 short sentences
"""

        try:

            summary = generate_response(
                prompt
            )

            if summary:

                return summary.strip()

            return (
                "Analysis completed successfully."
            )

        except Exception as e:

            logger.warning(
                f"Summary generation failed: {e}"
            )

            return (
                "Analysis completed successfully."
            )

    # ───────────────── STATS ─────────────────

    def _generate_stats(
        self,
        df: pd.DataFrame
    ):

        stats = []

        numeric_cols = df.select_dtypes(
            include=["number"]
        ).columns.tolist()

        for col in numeric_cols[:4]:

            try:

                total = float(
                    df[col].sum()
                )

                avg = float(
                    df[col].mean()
                )

                maximum = float(
                    df[col].max()
                )

                stats.append({

                    "label":
                        f"Total {col}",

                    "value":
                        f"{total:,.2f}"
                })

                stats.append({

                    "label":
                        f"Average {col}",

                    "value":
                        f"{avg:,.2f}"
                })

                stats.append({

                    "label":
                        f"Max {col}",

                    "value":
                        f"{maximum:,.2f}"
                })

            except Exception:

                continue

        return stats