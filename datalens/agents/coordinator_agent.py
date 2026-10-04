from utils.logger import setup_logger


logger = setup_logger(__name__)


class CoordinatorAgent:

    def decide(
        self,
        question: str
    ) -> dict:

        q = question.lower().strip()

        # -------------------------------------------------
        # SCHEMA / METADATA QUESTIONS
        # -------------------------------------------------

        schema_question = any(
            phrase in q
            for phrase in [
                "what columns",
                "which columns",
                "list columns",
                "show columns",
                "column names",
                "dataset columns",
                "dataset schema",
                "what is the schema",
                "show schema",
                "describe the dataset",
                "describe dataset",
                "dataset structure",
                "what fields",
                "which fields",
            ]
        )

        # -------------------------------------------------
        # SCHEMA-ONLY WORKFLOW
        # -------------------------------------------------

        if schema_question:

            workflow = {
                "schema_only": True,

                "run_chart": False,
                "run_insights": False,
                "run_recommendations": False,
                "run_kpis": False,
                "run_anomalies": False,
                "run_root_cause": False,
                "run_forecast": False,
                "forecast_only": False,
                "run_report": False,
            }

            logger.info(
                f"Coordinator workflow: {workflow}"
            )

            return workflow

        # -------------------------------------------------
        # NORMAL ANALYTICS
        # -------------------------------------------------

        workflow = {
            "schema_only": False,

            "run_chart": True,
            "run_insights": True,
            "run_recommendations": True,
            "run_kpis": True,
            "run_anomalies": True,
            "run_root_cause": True,
            "run_forecast": False,
            "forecast_only": False,
            "run_report": False,
        }

        # -------------------------------------------------
        # FORECAST DETECTION
        # -------------------------------------------------

        forecast_question = any(
            word in q
            for word in [
                "forecast",
                "forecasting",
                "predict future",
                "future sales",
                "future revenue",
                "future profit",
                "predict sales",
                "predict revenue",
                "predict profit",
                "next month",
                "next 3 months",
                "next 6 months",
                "next 12 months",
                "next year",
            ]
        )

        if forecast_question:

            workflow["run_forecast"] = True
            workflow["run_chart"] = True
            workflow["forecast_only"] = True

            logger.info(
                "Coordinator detected forecast request"
            )

        # -------------------------------------------------
        # REPORT DETECTION
        # -------------------------------------------------

        report_question = any(
            phrase in q
            for phrase in [
                "generate report",
                "create report",
                "make report",
                "prepare report",
                "business report",
                "pdf report",
                "generate pdf",
                "create pdf",
                "download report",
                "export report",
            ]
        )

        if report_question:

            workflow["run_report"] = True

            logger.info(
                "Coordinator detected report request"
            )

        # -------------------------------------------------
        # TREND
        # -------------------------------------------------

        if any(
            word in q
            for word in [
                "trend",
                "monthly",
                "daily",
                "yearly",
                "weekly",
                "over time",
            ]
        ):

            workflow["run_chart"] = True

        # -------------------------------------------------
        # INSIGHTS
        # -------------------------------------------------

        if any(
            word in q
            for word in [
                "summary",
                "insight",
                "analysis",
                "why",
            ]
        ):

            workflow["run_insights"] = True

        logger.info(
            f"Coordinator workflow: {workflow}"
        )

        return workflow