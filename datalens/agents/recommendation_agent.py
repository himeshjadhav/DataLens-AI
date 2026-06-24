from utils.logger import setup_logger

logger = setup_logger(__name__)


class RecommendationAgent:

    def generate(
        self,
        df,
        question: str
    ):

        if df is None or df.empty:
            return []

        recommendations = []

        q = question.lower()

        try:

            if "profit" in q:

                recommendations.extend([
                    "Focus on retaining high-profit customers.",
                    "Analyze drivers behind top-performing customers.",
                    "Reduce dependency on a few profit contributors."
                ])

            elif "sales" in q or "revenue" in q:

                recommendations.extend([
                    "Increase marketing for top-selling segments.",
                    "Identify products with declining sales.",
                    "Expand successful product categories."
                ])

            elif "region" in q:

                recommendations.extend([
                    "Prioritize investment in top-performing regions.",
                    "Investigate underperforming regions.",
                    "Compare regional buying behavior."
                ])

            else:

                recommendations.extend([
                    "Monitor trends regularly.",
                    "Investigate top contributors.",
                    "Look for growth opportunities."
                ])

            logger.info(
                "Recommendation Agent generated recommendations"
            )

            return recommendations

        except Exception as e:

            logger.error(
                f"Recommendation generation failed: {e}"
            )

            return []