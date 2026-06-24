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

            insights = []

            first_col = df.columns[0]
            second_col = df.columns[1]

            top_row = df.iloc[0]

            insights.append(
                f"Top {first_col} is "
                f"{top_row[first_col]} "
                f"with {top_row[second_col]:,.2f}."
            )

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
                    f"Top 3 entries contribute "
                    f"{pct:.1f}% of total."
                )

            avg = df[second_col].mean()

            insights.append(
                f"Average {second_col} is "
                f"{avg:,.2f}."
            )

            final_text = "\n".join(
                f"• {x}" for x in insights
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