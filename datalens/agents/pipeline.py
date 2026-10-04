"""

DataLens AI — Multi-Agent Pipeline Orchestrator

Parser → SQL Generator → Executor

"""



import time

import numpy as np
import pandas as pd



from agents.parser_agent import ParserAgent
from agents.semantic_enricher import SemanticQueryEnricher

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

from agents.forecast_agent import ForecastAgent

from agents.value_mapper import ValueMapper

from agents.report_agent import ReportAgent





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



        self.forecast_agent = ForecastAgent()



        self.report_agent = ReportAgent()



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

        # FORECAST-ONLY WORKFLOW

        # =====================================================



        if (

            workflow.get("forecast_only")

            and meta is not None

            and meta.get("df") is not None

        ):



            logger.info(

                "Running Forecast-Only workflow"

            )



            forecast_df = meta.get("df")



            # -------------------------------------------------

            # DETECT FORECAST METRIC FROM QUESTION

            # -------------------------------------------------



            metric_column = None



            metric_keywords = [

                "sales",

                "revenue",

                "profit",

                "quantity",

                "amount",

            ]



            question_lower = question.lower()



            for metric in metric_keywords:



                if metric in question_lower:



                    # Match against actual dataset columns

                    for column in forecast_df.columns:



                        if str(column).lower() == metric:



                            metric_column = column

                            break



                if metric_column:

                    break



            # -------------------------------------------------

            # FALLBACK TO SCHEMA

            # -------------------------------------------------



            if not metric_column:



                metric_column = (

                    schema.get("revenue_column")

                    or schema.get("profit_column")

                    or self.forecast_agent._choose_metric(

                        forecast_df

                    )

                )



            # -------------------------------------------------

            # FORECAST

            # -------------------------------------------------



            forecast_result = (

                self.forecast_agent.generate(

                    df=forecast_df,

                    question=question,

                    date_column=schema.get("date_column"),

                    metric_column=metric_column,

                    periods=6,

                )

            )



            if forecast_result is None:



                trace.total_ms = int(

                    (

                        time.perf_counter()

                        - t_start

                    ) * 1000

                )



                return QueryResponse(

                    question=request.question,

                    answer=(

                        "Unable to generate a forecast "

                        "from the available dataset."

                    ),

                    sql=None,

                    chart_title="Forecast",

                    chart_data=None,

                    stats=[],

                    table=None,

                    agent_trace=trace,

                    dataset_id=str(

                        request.dataset_id

                    ),

                    error="Forecast generation failed.",

                )



            # -------------------------------------------------

            # FORECAST CHART

            # -------------------------------------------------



            forecast_chart = forecast_result.get(

                "chart"

            )



            # -------------------------------------------------

            # FORECAST TABLE

            # -------------------------------------------------



            forecast_rows = []



            forecast_labels = (

                forecast_result

                .get("forecast", {})

                .get("labels", [])

            )



            forecast_values = (

                forecast_result

                .get("forecast", {})

                .get("values", [])

            )



            for label, value in zip(

                forecast_labels,

                forecast_values

            ):



                forecast_rows.append({

                    "period": label,

                    "forecast": value,

                })



            forecast_table = {

                "headers": [

                    "Period",

                    "Forecast"

                ],

                "rows": forecast_rows,

                "total_rows": len(

                    forecast_rows

                )

            }



            # -------------------------------------------------

            # FINAL FORECAST RESPONSE

            # -------------------------------------------------



            forecast_answer = (

                f"📈 Forecast for "

                f"{forecast_result.get('metric', 'metric')}:\n\n"

                f"{forecast_result.get('summary', '')}\n\n"

                "Projected values:\n"

                + "\n".join(

                    f"• {label}: {value:,.2f}"

                    for label, value in zip(

                        forecast_labels,

                        forecast_values

                    )

                )

            )



            trace.total_ms = int(

                (

                    time.perf_counter()

                    - t_start

                ) * 1000

            )



            logger.info(

                "Forecast-only workflow completed"

            )



            response = QueryResponse(

                question=request.question,

                answer=forecast_answer,

                sql="SQL not required — Forecast generated directly from historical dataset.",

                chart_title="Sales Forecast",

                chart_data=forecast_chart,

                stats=[],

                table=forecast_table,

                agent_trace=trace,

                dataset_id=str(

                    request.dataset_id

                ),

                error=None,

            )



            return response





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



        # =====================================================
        # SEMANTIC QUERY ENRICHMENT
        # =====================================================

        try:

            parsed = SemanticQueryEnricher.enrich(
                question=question,
                parsed=parsed,
                schema=schema,
            )

            logger.info(
                f"Semantic intent: {parsed}"
            )

        except Exception as e:

            logger.warning(
                f"Semantic enrichment failed: {e}"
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



        # Binary-rate results need query-aware interpretation.
        # A top/bottom query intentionally returns a truncated result,
        # so the generic Insight Agent must not treat that row as the
        # complete population or calculate contribution/average from it.
        if (
            df is not None
            and parsed.get("semantic_operation") == "binary_rate"
            and not df.empty
            and workflow.get("run_insights")
        ):
            rate_col = "attrition_rate"
            if rate_col not in df.columns:
                rate_candidates = [
                    c for c in df.columns
                    if "rate" in str(c).lower()
                ]
                rate_col = rate_candidates[0] if rate_candidates else None

            rate_dimension = next(
                (
                    d for d in (parsed.get("dimensions") or [])
                    if str(d).lower()
                    != str(parsed.get("rate_column", "")).lower()
                    and d in df.columns
                ),
                None,
            )

            if rate_col is not None:
                rate_values = pd.to_numeric(
                    df[rate_col],
                    errors="coerce"
                ).dropna()

                if not rate_values.empty:
                    direction = str(
                        (parsed.get("order_by") or {}).get(
                            "direction", "DESC"
                        )
                    ).upper()

                    is_top_bottom = parsed.get("intent") in {
                        "top_n",
                        "bottom_n",
                    }

                    if is_top_bottom and len(df) == 1:
                        row = df.iloc[0]
                        entity = (
                            str(row[rate_dimension])
                            if rate_dimension
                            else "the selected group"
                        )
                        value = float(row[rate_col])
                        label = (
                            "Highest"
                            if direction == "DESC"
                            else "Lowest"
                        )
                        entity_label = (
                            str(rate_dimension).replace("_", " ").title()
                            if rate_dimension
                            else "Group"
                        )
                        answer_text = (
                            f"{label} {entity_label}: {entity} "
                            f"with an attrition rate of {value:.2f}%."
                        )
                    else:
                        working = df.copy()
                        working["__rate_numeric__"] = pd.to_numeric(
                            working[rate_col],
                            errors="coerce"
                        )
                        working = working.dropna(
                            subset=["__rate_numeric__"]
                        )

                        if not working.empty:
                            highest = working.loc[
                                working["__rate_numeric__"].idxmax()
                            ]
                            lowest = working.loc[
                                working["__rate_numeric__"].idxmin()
                            ]
                            average = float(
                                working["__rate_numeric__"].mean()
                            )

                            if rate_dimension:
                                highest_entity = str(
                                    highest[rate_dimension]
                                )
                                lowest_entity = str(
                                    lowest[rate_dimension]
                                )
                                answer_text = (
                                    f"Highest {str(rate_dimension).replace('_', ' ').title()}: "
                                    f"{highest_entity} at "
                                    f"{float(highest['__rate_numeric__']):.2f}%. "
                                    f"Lowest: {lowest_entity} at "
                                    f"{float(lowest['__rate_numeric__']):.2f}%. "
                                    f"Average across the returned groups: "
                                    f"{average:.2f}%."
                                )
                            else:
                                answer_text = (
                                    f"Highest attrition rate: "
                                    f"{float(highest['__rate_numeric__']):.2f}%. "
                                    f"Lowest attrition rate: "
                                    f"{float(lowest['__rate_numeric__']):.2f}%. "
                                    f"Average: {average:.2f}%."
                                )
                        else:
                            answer_text = "No valid rate values were returned."
                    logger.info(
                        "Pipeline generated query-aware binary-rate insight"
                    )
                else:
                    answer_text = "No valid rate values were returned."
            else:
                answer_text = "No rate metric was returned by the query."

        else:
            answer_text = (
                self.insight_agent.generate(
                    df,
                    question
                )
                if (
                    df is not None
                    and workflow.get("run_insights")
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

        # REPORT AGENT

        # =====================================================



        report_result = None



        if (

            workflow.get("run_report")

            and meta is not None

            and meta.get("df") is not None

        ):



            logger.info("Running Report Agent")



            try:



                report_result = self.report_agent.generate(

                    question=request.question,

                    dataset_id=str(request.dataset_id),

                    answer=answer_text,

                    sql=sql,

                    chart_data=chart_data,

                    kpis=kpis,

                    table_data=table_data,

                    anomalies=anomalies,

                    root_causes=root_causes,

                    recommendations=recommendations,

                    forecast_result=None,

                )



                logger.info(

                    f"Report Agent result: {report_result}"

                )



            except Exception as e:



                logger.error(

                    f"Report generation failed: {e}"

                )



                report_result = {

                    "success": False,

                    "filename": None,

                    "path": None,

                    "message": str(e),

                }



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
            report_available=(
                bool(
                    report_result
                    and report_result.get("success")
                )
            ),

            report_filename=(
                report_result.get("filename")
                if (
                    report_result
                    and report_result.get("success")
                )
                else None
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