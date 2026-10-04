"""
DataLens AI — Multi-Agent Pipeline Orchestrator
Parser → SQL Generator → Executor
"""

import time
import numpy as np

from agents.parser_agent import ParserAgent
from agents.sql_agent import SQLGeneratorAgent
from agents.executor import QueryExecutor
from agents.schema_agent import SchemaAgent
from utils.dataset_store import DatasetStore
from agents.chart_agent import ChartAgent
from agents.insight_agent import InsightAgent
from agents.recommendation_agent import RecommendationAgent
from agents.kpi_agent import KPIAgent
from agents.coordinator_agent import CoordinatorAgent
from agents.anomaly_agent import AnomalyAgent
from agents.root_cause_agent import RootCauseAgent
from agents.value_mapper import ValueMapper

from schemas import (
    QueryRequest,
    QueryResponse,
    AgentTrace,
)

from utils.cache import QueryCache
from utils.logger import setup_logger
from utils.pii import mask_pii

from config import settings


logger = setup_logger(__name__)

cache = QueryCache()


class AnalyticsPipeline:

    def __init__(self):

        self.parser = ParserAgent()

        self.sql_gen = SQLGeneratorAgent()

        self.executor = QueryExecutor()

        self.schema_agent = SchemaAgent()

        self.store = DatasetStore()

        self.chart_agent = ChartAgent()

        self.insight_agent = InsightAgent()

        self.recommendation_agent = RecommendationAgent()

        self.kpi_agent = KPIAgent()

        self.coordinator_agent = CoordinatorAgent()

        self.anomaly_agent = AnomalyAgent()

        self.root_cause_agent = RootCauseAgent()

        # Display-only categorical value mapper
        self.value_mapper = ValueMapper()

    # =========================================================
    # MAIN PIPELINE
    # =========================================================

    async def run(
        self,
        request: QueryRequest
    ) -> QueryResponse:

        t_start = time.perf_counter()

        question = request.question

        workflow = self.coordinator_agent.decide(
            question
        )

        # =====================================================
        # PII MASKING
        # =====================================================

        if settings.pii_masking:

            question = mask_pii(
                question
            )

        # =====================================================
        # CACHE CHECK
        # =====================================================

        if settings.query_cache_enabled:

            cached = cache.get(
                question,
                request.dataset_id
            )

            if cached:

                logger.info(
                    f"Cache hit: {question[:60]}"
                )

                return cached

        trace = AgentTrace()

        # =====================================================
        # SCHEMA AGENT
        # =====================================================

        schema = {}
        meta = None

        try:

            meta = self.store.get_meta(
                request.dataset_id
            )

            if meta:

                columns = (
                    meta["df"]
                    .columns
                    .tolist()
                )

                schema = (
                    self.schema_agent
                    .analyze(
                        columns,
                        meta["df"]
                    )
                )

                logger.info(
                    f"Schema detected: {schema}"
                )

        except Exception as e:

            logger.warning(
                f"Schema detection failed: {e}"
            )

        # =====================================================
        # SCHEMA-ONLY RESPONSE
        # =====================================================

        if workflow.get(
            "schema_only"
        ):

            trace.total_ms = int(
                (
                    time.perf_counter()
                    - t_start
                ) * 1000
            )

            schema_rows = []

            if (
                meta
                and meta.get("df") is not None
            ):

                dataset_df = meta["df"]

                for col in dataset_df.columns:

                    dtype = str(
                        dataset_df[col].dtype
                    )

                    if col == schema.get(
                        "patient_column"
                    ):

                        role = "Patient identifier"

                    elif col == schema.get(
                        "date_column"
                    ):

                        role = "Date / time"

                    elif col in schema.get(
                        "identifier_columns",
                        []
                    ):

                        role = "Identifier"

                    elif col in schema.get(
                        "metric_columns",
                        []
                    ):

                        role = "Numeric metric"

                    elif col in schema.get(
                        "category_columns",
                        []
                    ):

                        role = "Category / dimension"

                    else:

                        role = "Other"

                    schema_rows.append({
                        "column": str(col),
                        "data_type": dtype,
                        "role": role
                    })

            answer_lines = [

                f"Dataset domain: "
                f"{schema.get('domain', 'general')}",

                "",

                "Detected columns:"
            ]

            for row in schema_rows:

                answer_lines.append(
                    f"• {row['column']} — "
                    f"{row['role']} "
                    f"({row['data_type']})"
                )

            schema_table = {

                "headers": [
                    "Column",
                    "Data Type",
                    "Role"
                ],

                "rows": schema_rows,

                "total_rows": len(
                    schema_rows
                )
            }

            response = QueryResponse(

                question=request.question,

                answer="\n".join(
                    answer_lines
                ),

                sql=None,

                chart_title=None,

                chart_data=None,

                stats=[],

                table=schema_table,

                agent_trace=trace,

                dataset_id=str(
                    request.dataset_id
                ),

                error=None,
            )

            return response

        # =====================================================
        # STAGE 1 — PARSE INTENT
        # =====================================================

        t1 = time.perf_counter()

        try:

            parsed = await self.parser.parse(
                question,
                schema
            )

        except Exception as e:

            logger.warning(
                f"Parser failed: {e}, "
                "using fallback parser"
            )

            # -------------------------------------------------
            # SCHEMA-AWARE FALLBACK
            # -------------------------------------------------

            fallback_metric = (

                schema.get(
                    "revenue_column"
                )

                or (
                    schema.get(
                        "metric_columns",
                        [None]
                    )[0]
                )
            )

            fallback_dimension = (

                schema.get(
                    "category_columns",
                    [None]
                )[0]

                or schema.get(
                    "entity_column"
                )
            )

            parsed = {

                "intent": "aggregate",

                "metric": fallback_metric,

                "dimensions": (

                    [fallback_dimension]

                    if fallback_dimension

                    else []
                ),

                "filters": [],

                "limit": 10,

                "aggregation": "sum",

                "order_by": None
            }

            logger.info(
                f"Fallback parsed intent: {parsed}"
            )

        trace.parser_ms = int(
            (
                time.perf_counter()
                - t1
            ) * 1000
        )

        # =====================================================
        # STAGE 2 — GENERATE SQL
        # =====================================================

        t2 = time.perf_counter()

        sql = None

        try:

            sql = await self.sql_gen.generate(
                question,
                parsed,
                request.dataset_id,
                schema
            )

        except Exception as e:

            logger.error(
                f"SQL generation failed: {e}"
            )

        trace.sql_gen_ms = int(
            (
                time.perf_counter()
                - t2
            ) * 1000
        )

        # =====================================================
        # STAGE 3 — EXECUTE SQL
        # =====================================================

        t3 = time.perf_counter()

        df = None

        exec_error = None

        if sql:

            try:

                df = await self.executor.run_sql(
                    sql,
                    request.dataset_id
                )

            except Exception as e:

                logger.warning(
                    f"SQL execution error: {e}"
                )

                exec_error = str(e)

        trace.executor_ms = int(
            (
                time.perf_counter()
                - t3
            ) * 1000
        )

        # =====================================================
        # TABLE + CHART PROCESSING
        # =====================================================

        trace.viz_ms = 0

        table_data = None

        chart_data = None

        # Original SQL result remains untouched
        display_df = df

        if (
            df is not None
            and not df.empty
        ):

            try:

                # -------------------------------------------------
                # DISPLAY-ONLY VALUE MAPPING
                # -------------------------------------------------
                #
                # df:
                #   Original SQL result.
                #
                # display_df:
                #   UI-friendly result.
                #
                # SQL/KPI calculations continue using df.
                # -------------------------------------------------

                try:

                    display_df = (
                        self.value_mapper.map_result(
                            df
                        )
                    )

                    logger.info(
                        "Value Mapper applied "
                        "to query result"
                    )

                except Exception as e:

                    logger.warning(
                        f"Value mapping failed: {e}"
                    )

                    display_df = df

                # -------------------------------------------------
                # JSON-SAFE TABLE ROWS
                # -------------------------------------------------

                safe_rows = []

                records = (
                    display_df
                    .fillna("")
                    .to_dict(
                        orient="records"
                    )
                )

                for row in records:

                    clean_row = {}

                    for key, value in row.items():

                        if isinstance(
                            value,
                            np.integer
                        ):

                            clean_row[key] = int(
                                value
                            )

                        elif isinstance(
                            value,
                            np.floating
                        ):

                            clean_row[key] = float(
                                value
                            )

                        else:

                            clean_row[key] = str(
                                value
                            )

                    safe_rows.append(
                        clean_row
                    )

                # -------------------------------------------------
                # TABLE
                # -------------------------------------------------

                table_data = {

                    "headers": [
                        str(col)
                        for col in display_df.columns
                    ],

                    "rows": safe_rows,

                    "total_rows": len(
                        safe_rows
                    )
                }

                # -------------------------------------------------
                # CHART
                # -------------------------------------------------

                if workflow.get(
                    "run_chart"
                ):

                    chart_data = (
                        self.chart_agent.generate(
                            display_df,
                            question
                        )
                    )

            except Exception as e:

                logger.error(
                    f"Table/chart conversion failed: {e}"
                )

                table_data = None

                chart_data = None

        # =====================================================
        # INSIGHT AGENT
        # =====================================================

        answer_text = (

            self.insight_agent.generate(
                df,
                question
            )

            if (
                df is not None
                and workflow.get(
                    "run_insights"
                )
            )

            else "Analysis completed successfully."
        )

        # =====================================================
        # KPI AGENT
        # =====================================================

        # IMPORTANT:
        # Use ORIGINAL df.
        #
        # Value mapping must not affect KPI calculations.

        kpis = (

            self.kpi_agent.generate(
                df=df,
                parsed=parsed
            )

            if (
                df is not None
                and workflow.get(
                    "run_kpis"
                )
            )

            else []
        )

        # =====================================================
        # ANOMALY AGENT
        # =====================================================

        anomalies = (

            self.anomaly_agent.detect(
                df
            )

            if (
                df is not None
                and workflow.get(
                    "run_anomalies"
                )
            )

            else []
        )

        # =====================================================
        # ROOT CAUSE AGENT
        # =====================================================

        source_df = (
            meta.get("df")
            if meta is not None
            else None
        )

        root_causes = (
            self.root_cause_agent.generate(
                df=df,
                source_df=source_df
            )
            if (
                df is not None
                and workflow.get("run_root_cause")
            )
            else []
        )

        # =====================================================
        # RECOMMENDATION AGENT
        # =====================================================

        recommendations = (
            self.recommendation_agent.generate(
                df=df,
                question=question,
                insights=answer_text,
                root_cause=root_causes,
                anomalies=anomalies
            )
            if (
                df is not None
                and workflow.get("run_recommendations")
            )
            else []
        )

        # =====================================================
        # FINAL RESPONSE
        # =====================================================

        response = QueryResponse(

            question=request.question,

            answer=(
                answer_text

                + (
                    "\n\n⚠ Anomalies Detected:\n"
                    + "\n".join(
                        (
                            f"• {a['entity']} "
                            f"({a['value']:,.2f})\n"
                            f"  Metric: {a.get('metric', 'N/A')}\n"
                            f"  Direction: {a.get('direction', 'N/A')}\n"
                            f"  Severity: {a.get('severity', 'N/A')}\n"
                            f"  Z-score: {a.get('z_score', 'N/A')}\n"
                            f"  Deviation: "
                            f"{a.get('deviation_pct', 0):.1f}%\n"
                            f"  → {a.get('explanation', 'Anomalous value detected.')}"
                        )
                        for a in anomalies
                    )
                    if anomalies
                    else ""
                )

                + (
                    "\n\n📌 Root Cause Analysis:\n"
                    + "\n".join(
                        f"• {c}"
                        for c in root_causes
                    )
                    if root_causes
                    else ""
                )

                + "\n\nRecommendations:\n"
                + "\n".join(
                    f"• {r}"
                    for r in recommendations
                )
            ),

            sql=(
                str(sql)
                if sql
                else None
            ),

            chart_title=(
                "Analytics Visualization"
            ),

            chart_data=chart_data,

            stats=kpis,

            table=table_data,

            agent_trace=trace,

            dataset_id=str(
                request.dataset_id
            ),

            error=exec_error,
        )

        # =====================================================
        # CACHE STORE
        # =====================================================

        if (
            settings.query_cache_enabled
            and not exec_error
        ):

            cache.set(
                question,
                request.dataset_id,
                response
            )

        # =====================================================
        # FINAL PIPELINE TIMING
        # =====================================================

        trace.total_ms = int(
            (
                time.perf_counter()
                - t_start
            ) * 1000
        )

        logger.info(
            f"Pipeline complete in "
            f"{trace.total_ms}ms"
        )

        return response