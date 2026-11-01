"""

DataLens AI — Multi-Agent Pipeline Orchestrator

Parser → SQL Generator → Executor

"""



import time

import numpy as np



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



    @staticmethod
    def _format_result_value(column, value):
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return str(value)
        name = str(column).lower()
        is_rate = ("rate" in name or "percent" in name or "percentage" in name or name.endswith("_pct"))
        if is_rate:
            if abs(numeric) <= 1.0:
                numeric *= 100.0
            return f"{numeric:.2f}%"
        if "income" in name or "salary" in name or "revenue" in name or "profit" in name:
            return f"{numeric:,.2f}"
        if numeric.is_integer():
            return f"{int(numeric):,}"
        return f"{numeric:,.2f}"

    def _build_query_grounded_summary(self, question, df, parsed):
        if df is None or df.empty:
            return "KEY FINDING\nNo matching results were returned for this query."

        q = str(question).lower()
        columns = list(df.columns)
        lower_map = {str(c).lower(): c for c in columns}
        order_by = parsed.get("order_by") or {}
        order_field = order_by.get("field") if isinstance(order_by, dict) else None
        primary = None
        for candidate in [order_field, parsed.get("metric"), "attrition_rate", "company_attrition_rate"]:
            if not candidate:
                continue
            cl = str(candidate).lower()
            if cl in lower_map:
                primary = lower_map[cl]
                break
            matches = [c for c in columns if cl in str(c).lower() or str(c).lower() in cl]
            if matches:
                primary = matches[0]
                break

        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
        # A categorical column cannot be used as the primary numeric metric.
        # Fall back to an available numeric result column.
        if primary is not None and primary not in numeric_cols:
            primary = None
        if primary is None and numeric_cols:
            preferred = [
                c for c in numeric_cols
                if str(c).lower() not in {"employee_count", "count", "id"}
            ]
            primary = preferred[0] if preferred else numeric_cols[0]

        dimensions = parsed.get("dimensions") or []
        label_col = next((d for d in dimensions if d in df.columns), None)
        if label_col is None:
            text_cols = df.select_dtypes(exclude=["number"]).columns.tolist()
            label_col = text_cols[0] if text_cols else None

        if primary is None:
            return f"KEY FINDING\nThe query returned {len(df)} result(s).\n\nEVIDENCE\nThe returned result set contains the requested analysis."

        work = df.copy()
        work["__primary__"] = work[primary].astype(float)
        direction = str(order_by.get("direction", "DESC")).upper() if isinstance(order_by, dict) else "DESC"
        ascending = direction == "ASC"
        if any(w in q for w in ["lowest", "minimum", "bottom", "least"]):
            ascending = True
        elif any(w in q for w in ["highest", "maximum", "top", "most"]):
            ascending = False
        work = work.sort_values("__primary__", ascending=ascending)
        top = work.iloc[0]
        top_name = str(top[label_col]) if label_col else "the leading result"

        # Exact HR retention summary, grounded in returned values.
        if parsed.get("semantic_operation") == "hr_retention_analysis" and "attrition_rate" in lower_map:
            rate_col = lower_map["attrition_rate"]
            company_col = lower_map.get("company_attrition_rate")
            gap_col = lower_map.get("attrition_gap")
            top_rate = float(top[rate_col])
            company_rate = float(top[company_col]) if company_col else float(df[rate_col].mean())
            gap = float(top[gap_col]) if gap_col else top_rate - company_rate
            evidence = []
            for _, row in work.head(3).iterrows():
                evidence.append(f"{row[label_col]}: {self._format_result_value(rate_col, row[rate_col])}")
            return (
                "KEY FINDING\n"
                f"{top_name} requires the most attention, with the highest employee attrition rate at {self._format_result_value(rate_col, top_rate)}.\n\n"
                "EVIDENCE\n"
                f"{'; '.join(evidence)}. {top_name} is {abs(gap):.2f} percentage points {'above' if gap >= 0 else 'below'} the company attrition rate of {self._format_result_value(company_col or rate_col, company_rate)}.\n\n"
                "BUSINESS IMPACT\n"
                f"{top_name} has the highest attrition rate among the groups returned by this query, making it the clearest retention priority in this result set.\n\n"
                "RECOMMENDED ACTION\n"
                f"Prioritize {top_name} for retention review and investigate the employee factors represented in the dataset, including overtime, job role, compensation, and satisfaction."
            )

        metric_label = str(primary).replace("_", " ")
        top_value = self._format_result_value(primary, top[primary])
        evidence = []
        for _, row in work.head(3).iterrows():
            label = str(row[label_col]) if label_col else "Result"
            evidence.append(f"{label}: {self._format_result_value(primary, row[primary])}")
        qualifier = "lowest" if ascending else "highest"
        finding = (
            f"{top_name} has the {qualifier} {metric_label} among the returned results at {top_value}."
            if len(work) > 1
            else f"The query returned {top_name} with {metric_label} of {top_value}."
        )
        return (
            f"KEY FINDING\n{finding}\n\n"
            f"EVIDENCE\n{'; '.join(evidence)}.\n\n"
            f"BUSINESS IMPACT\nThe result identifies the leading value for {metric_label} in the groups returned by this query.\n\n"
            f"RECOMMENDED ACTION\nReview the factors represented in the returned results that may explain why {top_name} leads this metric."
        )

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

        if not meta or meta.get("df") is None:
            dataset_id = str(request.dataset_id)
            logger.warning(
                "Query requested for dataset %s, but it is not loaded in the in-memory store",
                dataset_id,
            )
            raise ValueError(
                f"Dataset '{dataset_id}' is not loaded. "
                "Upload the dataset again after restarting the backend."
            )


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

                charts=[forecast_chart] if forecast_chart else [],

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

        # Multiple chart configurations for the dashboard.
        # chart_data remains the backward-compatible primary chart.
        charts = []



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



                if workflow.get("run_chart"):

                    chart_start = time.perf_counter()

                    # Generate the primary chart using parsed intent.
                    chart_data = self.chart_agent.generate(
                        df=display_df,
                        question=question,
                        parsed_intent=parsed,
                    )

                    # HR rate results are deterministic: use a readable
                    # category bar chart and convert decimal rates to %.
                    if parsed.get("semantic_operation") in {
                        "binary_rate",
                        "hr_retention_analysis",
                    }:
                        rate_column = next(
                            (
                                column
                                for column in display_df.columns
                                if str(column).lower() == "attrition_rate"
                            ),
                            None,
                        )

                        if rate_column is not None and len(display_df.columns) > 0:
                            label_column = next(
                                (
                                    column
                                    for column in display_df.columns
                                    if str(column).lower() not in {
                                        "attrition_rate",
                                        "company_attrition_rate",
                                        "attrition_gap",
                                        "employee_count",
                                    }
                                    and not str(column).lower().startswith("avg_")
                                ),
                                display_df.columns[0],
                            )

                            rate_values = []
                            for value in display_df[rate_column].tolist():
                                try:
                                    numeric_value = float(value)
                                    if abs(numeric_value) <= 1.0:
                                        numeric_value *= 100.0
                                    rate_values.append(numeric_value)
                                except (TypeError, ValueError):
                                    rate_values.append(0.0)

                            chart_data = {
                                "labels": [
                                    str(value)
                                    for value in display_df[label_column].tolist()
                                ],
                                "values": rate_values,
                                "dataset_label": "Attrition Rate (%)",
                                "chart_type": "bar",
                                "value_format": "percentage",
                                "title": "Attrition Rate by Department",
                            }

                    # Generate up to four relevant charts from the SQL result.
                    try:
                        charts = self.chart_agent.generate_multiple(
                            df=display_df,
                            question=question,
                            parsed_intent=parsed,
                            primary_chart=chart_data,
                            max_charts=4,
                            source_df=meta.get("df") if isinstance(meta, dict) else None,
                        )

                        if not charts and chart_data:
                            charts = [chart_data]

                        # Keep the legacy single-chart field populated.
                        if charts and not chart_data:
                            chart_data = charts[0]

                        logger.info(
                            f"Generated {len(charts)} dashboard chart(s)"
                        )

                    except Exception as chart_error:
                        logger.warning(
                            f"Multiple chart generation failed: {chart_error}"
                        )
                        charts = [chart_data] if chart_data else []

                    trace.viz_ms = int(
                        (time.perf_counter() - chart_start) * 1000
                    )



            except Exception as e:



                logger.error(

                    f"Table/chart conversion failed: {e}"

                )



                table_data = None



                chart_data = None

                charts = []



        # =====================================================
        # INSIGHT AGENT
        # =====================================================

        answer_text = (
            self.insight_agent.generate(df, question)
            if (df is not None and workflow.get("run_insights"))
            else "Analysis completed successfully."
        )

        # =====================================================
        # QUERY-GROUNDED EXECUTIVE SUMMARY
        # =====================================================
        if df is not None and not df.empty:
            try:
                grounded = self._build_query_grounded_summary(
                    question=question,
                    df=df,
                    parsed=parsed,
                )
                if grounded:
                    answer_text = grounded
                    logger.info("Pipeline generated query-grounded summary")
            except Exception as e:
                logger.warning(f"Query-grounded summary generation failed: {e}")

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

                anomalies=anomalies,

                source_df=source_df

            )

            if (

                df is not None

                and workflow.get("run_recommendations")

            )

            else []

        )



        # =====================================================

        if parsed.get("semantic_operation") == "hr_retention_analysis" and df is not None and not df.empty:
            try:
                rate_col = next(c for c in df.columns if str(c).lower() == "attrition_rate")
                label_col = next(
                    c for c in df.columns
                    if str(c).lower() not in {"attrition_rate", "company_attrition_rate", "attrition_gap", "employee_count"}
                    and not str(c).lower().startswith("avg_")
                )
                top = df.loc[df[rate_col].astype(float).idxmax()]
                top_name = str(top[label_col])
                top_rate = float(top[rate_col])
                if top_rate <= 1:
                    top_rate *= 100
                recommendations = [
                    f"Prioritize retention analysis for {top_name}, which has the highest attrition rate in the returned results ({top_rate:.2f}%).",
                    f"Compare overtime, job role, compensation, and satisfaction patterns within {top_name} against lower-attrition departments.",
                    "Use the company attrition benchmark and department gap to prioritize targeted retention interventions."
                ]
            except Exception as e:
                logger.warning(f"HR recommendation grounding failed: {e}")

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
                            f"• {a['entity']} ({a['value']:,.2f})\n"
                            f"  Metric: {a.get('metric', 'N/A')}\n"
                            f"  Direction: {a.get('direction', 'N/A')}\n"
                            f"  Severity: {a.get('severity', 'N/A')}\n"
                            f"  Z-score: {a.get('z_score', 'N/A')}\n"
                            f"  Deviation: {a.get('deviation_pct', 0):.1f}%\n"
                            f"  → {a.get('explanation', 'Anomalous value detected.')}"
                        )
                        for a in anomalies
                    )
                    if anomalies and any(
                        token in str(question).lower()
                        for token in ("anomal", "unusual", "outlier")
                    )
                    else ""
                )

                + (
                    "\n\n📌 Root Cause Analysis:\n"
                    + "\n".join(f"• {c}" for c in root_causes)
                    if root_causes and any(
                        token in str(question).lower()
                        for token in ("root cause", "why", "cause", "reason", "driver")
                    )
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
                "Attrition Rate by Department"
                if parsed.get("semantic_operation") == "hr_retention_analysis"
                else "Analytics Visualization"
            ),



            chart_data=chart_data,

            charts=charts,



            stats=kpis,

            # Structured intelligence outputs for dedicated frontend sections
            root_causes=root_causes,
            recommendations=recommendations,
            anomalies=anomalies,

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
