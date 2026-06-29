from utils.logger import setup_logger

logger = setup_logger(__name__)


class CoordinatorAgent:

    def decide(self, question: str):

        q = question.lower()

        workflow = {
            "run_chart": True,
            "run_insights": True,
            "run_recommendations": True,
            "run_kpis": True,
            "run_anomalies": True,
            "run_root_cause": True,
        }

        # Simple routing rules

        if any(
            word in q
            for word in [
                "trend",
                "monthly",
                "daily",
                "yearly",
                "over time"
            ]
        ):
            workflow["run_chart"] = True

        if any(
            word in q
            for word in [
                "summary",
                "insight",
                "analysis"
            ]
        ):
            workflow["run_insights"] = True

        logger.info(
            f"Coordinator workflow: {workflow}"
        )

        return workflow