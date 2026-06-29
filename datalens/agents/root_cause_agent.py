from utils.logger import setup_logger

logger = setup_logger(__name__)


class RootCauseAgent:

    def generate(self, df):

        if df is None or df.empty:
            return []

        try:

            first_col = df.columns[0]
            second_col = df.columns[1]

            total = float(
                df[second_col].sum()
            )

            causes = []

            top = df.iloc[0]

            contribution = (
                float(top[second_col])
                / total
                * 100
            ) if total else 0

            if contribution > 30:

                causes.append(
                    f"{top[first_col]} contributes "
                    f"{contribution:.1f}% of the total, "
                    "indicating a strong dependency "
                    "on a single entity."
                )

            elif contribution > 20:

                causes.append(
                    f"{top[first_col]} is responsible "
                    f"for {contribution:.1f}% of total "
                    "performance."
                )

            else:

                causes.append(
                    "Performance is well distributed "
                    "across the top entities."
                )

            # Variation

            maximum = float(
                df[second_col].max()
            )

            minimum = float(
                df[second_col].min()
            )

            ratio = (
                maximum / minimum
            ) if minimum != 0 else 0

            if ratio > 5:

                causes.append(
                    "Large variation exists between "
                    "highest and lowest values."
                )

            logger.info(
                "Root Cause Agent generated analysis"
            )

            return causes

        except Exception as e:

            logger.error(
                f"Root Cause Agent failed: {e}"
            )

            return []