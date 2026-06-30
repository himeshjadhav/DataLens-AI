from utils.logger import setup_logger

logger = setup_logger(__name__)


class RecommendationAgent:

    def generate(
        self,
        df,
        question: str,
        insights,
        root_cause,
        anomalies

    ):

        if df is None or df.empty:
            return []

        try:

            first_col = df.columns[0]
            second_col = df.columns[1]

            top_row = df.iloc[0]

            top_name = str(
                top_row[first_col]
            )

            top_value = float(
                top_row[second_col]
            )

            total = float(
                df[second_col].sum()
            )

            contribution = (
                top_value / total * 100
            ) if total else 0

            recommendations = []

            col = first_col.lower()
            metric = second_col.lower()

            # ----------------------------
            # CUSTOMER
            # ----------------------------

            if "customer" in col:

                recommendations.append(
                    f"Strengthen relationships with {top_name}, your highest-performing customer."
                )

                recommendations.append(
                    "Launch loyalty and retention programs for high-value customers."
                )

                recommendations.append(
                    "Diversify revenue by acquiring new customers to reduce dependency."
                )

            # ----------------------------
            # PRODUCT
            # ----------------------------

            elif "product" in col:

                recommendations.append(
                    f"Increase inventory for '{top_name}' to meet customer demand."
                )

                recommendations.append(
                    "Bundle top-performing products with complementary items."
                )

                recommendations.append(
                    "Analyze pricing strategies of successful products."
                )

            # ----------------------------
            # CATEGORY
            # ----------------------------

            elif "category" in col:

                recommendations.append(
                    f"Continue investing in the '{top_name}' category as it leads overall performance."
                )

                recommendations.append(
                    "Evaluate underperforming categories for optimization opportunities."
                )

                recommendations.append(
                    "Promote cross-selling between strong and weaker categories."
                )

            # ----------------------------
            # REGION
            # ----------------------------

            elif "region" in col:

                recommendations.append(
                    f"Expand business initiatives in the '{top_name}' region."
                )

                recommendations.append(
                    "Review low-performing regions for growth opportunities."
                )

                recommendations.append(
                    "Allocate marketing resources based on regional performance."
                )

            # ----------------------------
            # STATE
            # ----------------------------

            elif "state" in col:

                recommendations.append(
                    f"Increase investments in '{top_name}' where business performance is strongest."
                )

                recommendations.append(
                    "Compare successful states to identify best practices."
                )

            # ----------------------------
            # GENERIC
            # ----------------------------

            else:

                recommendations.append(
                    "Focus on improving overall business performance."
                )

                recommendations.append(
                    "Monitor key performance indicators regularly."
                )

            # ----------------------------
            # Contribution-based advice
            # ----------------------------

            if contribution >= 50:

                recommendations.append(
                    "Business performance is highly concentrated. Reduce dependency by diversifying across additional entities."
                )

            elif contribution >= 30:

                recommendations.append(
                    "Monitor concentration levels to maintain a balanced performance portfolio."
                )

            else:

                recommendations.append(
                    "Current performance distribution appears healthy. Continue monitoring for changes."
                )

            # ----------------------------
            # Metric-specific advice
            # ----------------------------

            if "profit" in metric:

                recommendations.append(
                    "Improve profit margins by optimizing pricing and operational costs."
                )

            elif "sale" in metric or "revenue" in metric:

                recommendations.append(
                    "Increase revenue through targeted marketing and customer acquisition campaigns."
                )

            elif "quantity" in metric:

                recommendations.append(
                    "Review inventory levels to ensure product availability."
                )

            logger.info(
                "Recommendation Agent generated recommendations"
            )

            return recommendations

        except Exception as e:

            logger.error(
                f"Recommendation Agent failed: {e}"
            )

            return [
                "No recommendations available."
            ]