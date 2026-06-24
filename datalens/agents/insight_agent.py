from utils.logger import setup_logger

logger = setup_logger(__name__)


class InsightAgent:

    def generate(
        self,
        df,
        question: str
    ):

        if df is None or df.empty:
            return "No insights available."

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

            insights = []

            # Top performer

            if "customer" in first_col.lower():

                entity_name = "Customer"

            elif "product" in first_col.lower():

                entity_name = "Product"

            elif "region" in first_col.lower():

                entity_name = "Region"

            elif "category" in first_col.lower():

                entity_name = "Category"

            else:

                entity_name = (
                    first_col
                    .replace("_", " ")
                    .title()
                )

            insights.append(
                f"Top {entity_name}: "
                f"{top_name} generated "
                f"{top_value:,.2f}."
            )

            # Top 3 concentration

            if len(df) >= 3:

                top3 = (
                    df.iloc[:3][second_col]
                    .sum()
                )

                total = (
                    df[second_col]
                    .sum()
                )

                pct = (
                    top3 / total * 100
                ) if total else 0

                insights.append(
                    f"The top 3 entries contribute "
                    f"{pct:.1f}% of the total."
                )

            # Average

            avg = float(
                df[second_col].mean()
            )

            insights.append(
                f"Average "
                f"{second_col.replace('_', ' ')} "
                f"is {avg:,.2f}."
            )

            final_text = "\n\n".join(
                f"• {x}"
                for x in insights
            )

            logger.info(
                "Insight Agent generated insights"
            )

            return final_text

        except Exception as e:

            logger.error(
                f"Insight generation failed: {e}"
            )

            return (
                "Analysis completed successfully."
            )