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

    async def run(self, request: QueryRequest) -> QueryResponse:

        t_start = time.perf_counter()

        question = request.question
        workflow = self.coordinator_agent.decide(
    question
)

        # ── PII Masking ─────────────────────────────

        if settings.pii_masking:
            question = mask_pii(question)

        # ── Cache Check ────────────────────────────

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

        # ── Schema Agent ───────────────────────────

        schema = {}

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
                    .analyze(columns)
                )

                logger.info(
                    f"Schema detected: {schema}"
                )

        except Exception as e:

            logger.warning(
                f"Schema detection failed: {e}"
            )
        
        
        
        

        # ── Stage 1: Parse Intent ──────────────────

        t1 = time.perf_counter()

        try:

            parsed = await self.parser.parse(question)

        except Exception as e:

            logger.warning(
                f"Parser failed: {e}, using fallback parser"
            )

            # ── SCHEMA-AWARE FALLBACK ─────────
            # Use the actual detected column names instead of
            # hardcoded guesses like "total_amount", which may
            # not exist in the uploaded dataset.

            fallback_metric = schema.get(
                "revenue_column",
                "revenue"
            )

            fallback_dimension = schema.get(
                "product_column",
                "product_name"
            )

            parsed = {
                "intent": "top_n",
                "metric": fallback_metric,
                "dimensions": [fallback_dimension],
                "filters": [],
                "limit": 5,
                "aggregation": "sum",
                "order_by": {
                    "field": fallback_metric,
                    "direction": "desc"
                }
            }

            logger.info(
                f"Fallback parsed intent: {parsed}"
            )

        trace.parser_ms = int(
            (time.perf_counter() - t1) * 1000
        )

        # ── Stage 2: Generate SQL ──────────────────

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
            (time.perf_counter() - t2) * 1000
        )

        # ── Stage 3: Execute SQL ───────────────────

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
            (time.perf_counter() - t3) * 1000
        )

        trace.viz_ms = 0

        trace.total_ms = int(
            (time.perf_counter() - t_start) * 1000
        )

        # ── Table + Chart Processing ──────────────

        table_data = None

        chart_data = None

        if df is not None and not df.empty:

            try:

                safe_rows = []

                records = df.fillna("").to_dict(
                    orient="records"
                )

                for row in records:

                    clean_row = {}

                    for key, value in row.items():

                        if isinstance(value, np.integer):

                            clean_row[key] = int(value)

                        elif isinstance(value, np.floating):

                            clean_row[key] = float(value)

                        else:

                            clean_row[key] = str(value)

                    safe_rows.append(clean_row)

                # ── Table Format ──────────────────

                table_data = {

                    "headers": [
                        str(col)
                        for col in df.columns
                    ],

                    "rows": safe_rows,

                    "total_rows": len(safe_rows)
                }

                # ── Chart Agent ──────────────────

                chart_data = None

                if workflow["run_chart"]:

                    chart_data = (
                        self.chart_agent.generate(
                            df,
                            question
                        )
                    )

            except Exception as e:

                logger.error(
                    f"Table/chart conversion failed: {e}"
                )

        # ── Insight Agent ───────────────────────

        answer_text = (
            self.insight_agent.generate(
                df,
                question
            )
            if (
                df is not None
                and workflow["run_insights"]
            )
            else "Analysis completed successfully."
        )

        # ── KPI Agent ───────────────────────────

        kpis = (
            self.kpi_agent.generate(df)
            if (
                df is not None
                and workflow["run_kpis"]
            )
            else []
        )

        # ── Anomaly Agent ───────────────────────

        anomalies = (
            self.anomaly_agent.detect(df)
            if (
                df is not None
                and workflow["run_anomalies"]
            )
            else []
        )

        # ── Root Cause Agent ────────────────────

        root_causes = (
            self.root_cause_agent.generate(df)
            if (
                df is not None
                and workflow["run_root_cause"]
            )
            else []
        )

        # ── Recommendation Agent ────────────────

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
                and workflow["run_recommendations"]
            )
            else []
        )

        # ── Final Response ─────────────────────────

        response = QueryResponse(

            question=request.question,

            answer=(
                answer_text
                + (
                    "\n\n⚠ Anomalies Detected:\n"
                    + "\n".join(
                        f"• {a['entity']} ({a['value']:,.2f}) "
                        f"[Z={a['z_score']}]"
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

            sql=str(sql) if sql else None,

            chart_title="Analytics Visualization",

            chart_data=chart_data,

            stats=kpis,

            table=table_data,

            agent_trace=trace,

            dataset_id=str(request.dataset_id),

            error=exec_error,
        )
        # ── Cache Store ────────────────────────────

        if (
            settings.query_cache_enabled
            and not exec_error
        ):

            cache.set(
                question,
                request.dataset_id,
                response
            )

        logger.info(
            f"Pipeline complete in {trace.total_ms}ms"
        )

        return response
