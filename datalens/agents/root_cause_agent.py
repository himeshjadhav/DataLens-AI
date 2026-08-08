import pandas as pd

from utils.logger import setup_logger


logger = setup_logger(__name__)


class RootCauseAgent:

    def generate(
        self,
        df
    ):

        if df is None or df.empty:
            return []

        try:

            numeric_columns = list(
                df.select_dtypes(
                    include="number"
                ).columns
            )

            if not numeric_columns:
                return []

            metric_col = self._choose_metric(
                df,
                numeric_columns
            )

            values = pd.to_numeric(
                df[metric_col],
                errors="coerce"
            ).dropna()

            if values.empty:
                return []

            total = float(
                values.sum()
            )

            causes = []

            # -------------------------------------------------
            # SINGLE VALUE
            # -------------------------------------------------

            if len(df) == 1:

                causes.append(
                    "The result contains a single "
                    "aggregate value, so entity-level "
                    "root-cause analysis is not applicable."
                )

                return causes

            # -------------------------------------------------
            # ENTITY
            # -------------------------------------------------

            entity_col = self._find_entity_column(
                df,
                metric_col
            )

            if entity_col:

                top_index = values.idxmax()

                top_value = float(
                    df.loc[
                        top_index,
                        metric_col
                    ]
                )

                top_entity = str(
                    df.loc[
                        top_index,
                        entity_col
                    ]
                )

                contribution = (
                    top_value / total * 100
                ) if total else 0

                if contribution > 30:

                    causes.append(
                        f"{top_entity} contributes "
                        f"{contribution:.1f}% of the "
                        "analyzed total, indicating "
                        "a strong concentration."
                    )

                elif contribution > 20:

                    causes.append(
                        f"{top_entity} contributes "
                        f"{contribution:.1f}% of the "
                        "analyzed total."
                    )

                else:

                    causes.append(
                        "The analyzed performance is "
                        "relatively distributed across "
                        "the available entities."
                    )

            # -------------------------------------------------
            # VARIATION
            # -------------------------------------------------

            maximum = float(
                values.max()
            )

            minimum = float(
                values.min()
            )

            if minimum != 0:

                ratio = abs(
                    maximum / minimum
                )

                if ratio > 5:

                    causes.append(
                        "There is substantial variation "
                        "between the highest and lowest "
                        "observed values."
                    )

            # -------------------------------------------------
            # STANDARD DEVIATION
            # -------------------------------------------------

            if len(values) > 1:

                mean = float(
                    values.mean()
                )

                std = float(
                    values.std()
                )

                if mean != 0:

                    cv = abs(
                        std / mean
                    )

                    if cv > 0.75:

                        causes.append(
                            "High variability suggests that "
                            "performance is uneven across "
                            "the analyzed groups."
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

    @staticmethod
    def _choose_metric(
        df,
        numeric_columns
    ):

        preferred = [
            "total_profit",
            "profit",
            "sales",
            "revenue",
            "amount",
            "billing_amount",
            "admission_deposit",
            "total_count",
            "count",
        ]

        for preferred_name in preferred:

            for col in numeric_columns:

                if str(col).lower() == preferred_name:
                    return col

        return numeric_columns[-1]

    @staticmethod
    def _find_entity_column(
        df,
        metric_col
    ):

        for col in df.columns:

            if col == metric_col:
                continue

            if not pd.api.types.is_numeric_dtype(
                df[col]
            ):

                return col

        return None