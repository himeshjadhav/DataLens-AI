import pandas as pd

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

            numeric_columns = list(
                df.select_dtypes(
                    include="number"
                ).columns
            )

            # -------------------------------------------------
            # NO NUMERIC DATA
            # -------------------------------------------------

            if not numeric_columns:

                return (
                    "The query returned categorical "
                    "or metadata information without "
                    "a numeric measure to summarize."
                )

            metric_col = self._choose_metric(df, numeric_columns)

            # -------------------------------------------------
            # SINGLE VALUE RESULT
            # -------------------------------------------------

            if (
                len(df) == 1
                and len(df.columns) == 1
            ):

                value = float(
                    df.iloc[0][metric_col]
                )

                label = self._friendly_metric(
                    metric_col
                )

                logger.info(
                    "Insight Agent generated single-value insight"
                )

                return (
                    f"• {label.title()}: "
                    f"{self._format(value, metric_col)}."
                )

            # -------------------------------------------------
            # ENTITY COLUMN
            # -------------------------------------------------

            entity_col = self._find_entity_column(
                df,
                metric_col
            )

            # -------------------------------------------------
            # BASIC METRICS
            # -------------------------------------------------

            values = pd.to_numeric(
                df[metric_col],
                errors="coerce"
            ).dropna()

            if values.empty:

                return (
                    "No numeric values were available "
                    "for insight generation."
                )

            total = float(values.sum())
            average = float(values.mean())
            maximum = float(values.max())
            minimum = float(values.min())

            std = float(
                values.std()
            ) if len(values) > 1 else 0.0

            insights = []

            # -------------------------------------------------
            # TOP PERFORMER
            # -------------------------------------------------

            additive_metric = self._is_additive_metric(metric_col)
            can_calculate_contribution = (
                additive_metric
                and total > 0
                and bool((values >= 0).all())
            )

            if entity_col:

                top_index = (
                    df[metric_col]
                    .astype(float)
                    .idxmax()
                )

                top_name = str(
                    df.loc[
                        top_index,
                        entity_col
                    ]
                )

                top_value = float(
                    df.loc[
                        top_index,
                        metric_col
                    ]
                )

                entity = self._friendly_entity(
                    entity_col
                )

                metric_name = (
                    self._friendly_metric(
                        metric_col
                    )
                )

                top_insight = (
                    f"Top {entity}: {top_name} had "
                    f"{self._format(top_value, metric_col)} "
                    f"for {metric_name}"
                )
                if can_calculate_contribution:
                    contribution = top_value / total * 100
                    top_insight += f", representing {contribution:.1f}% of the total"
                insights.append(top_insight + ".")

                # Top 3
                if len(df) >= 3 and can_calculate_contribution:

                    top3 = float(
                        pd.to_numeric(
                            df[metric_col],
                            errors="coerce"
                        )
                        .nlargest(3)
                        .sum()
                    )

                    pct = (
                        top3 / total * 100
                    ) if total else 0

                    insights.append(
                        f"The top 3 {entity.lower()}s "
                        f"contribute {pct:.1f}% "
                        f"of the analyzed total."
                    )

            # -------------------------------------------------
            # AVERAGE
            # -------------------------------------------------

            metric_name = self._friendly_metric(
                metric_col
            )

            insights.append(
                f"Average {metric_name} is "
                f"{self._format(average, metric_col)}."
            )

            # -------------------------------------------------
            # VARIATION
            # -------------------------------------------------

            if average != 0:

                cv = abs(
                    std / average
                )

                if cv < 0.20:

                    insights.append(
                        "The analyzed values are "
                        "relatively consistent."
                    )

                elif cv < 0.50:

                    insights.append(
                        "The analyzed values show "
                        "moderate variation."
                    )

                else:

                    insights.append(
                        "The analyzed values show "
                        "significant variation."
                    )

            # -------------------------------------------------
            # RANGE
            # -------------------------------------------------

            if maximum != minimum:

                insights.append(
                    f"The observed range is "
                    f"{self._format(minimum, metric_col)} "
                    f"to "
                    f"{self._format(maximum, metric_col)}."
                )

            logger.info(
                "Insight Agent generated insights"
            )

            return "\n\n".join(
                f"• {item}"
                for item in insights
            )

        except Exception as e:

            logger.error(
                f"Insight generation failed: {e}"
            )

            return (
                "The analysis completed, but "
                "detailed insights could not "
                "be generated for this result."
            )

    # -----------------------------------------------------
    # METRIC
    # -----------------------------------------------------

    @staticmethod
    def _choose_metric(
        df,
        numeric_columns
    ):

        preferred = [
            "total_profit",
            "profit",
            "total_sales",
            "sales",
            "revenue",
            "total_revenue",
            "total_amount",
            "amount",
            "total_count",
            "count",
        ]

        # Prefer explicit aggregate aliases before domain-specific raw metric names.
        for col in numeric_columns:
            name = str(col).strip().lower()
            if name.startswith(("total_", "sum_", "avg_", "count_")):
                return col

        for preferred_name in preferred:

            for col in numeric_columns:

                if str(col).lower() == preferred_name:
                    return col

        dimension_names = {
            "year", "month", "quarter", "day", "week", "hour",
            "index", "row_number", "ordinal",
        }
        measures = [
            col for col in numeric_columns
            if str(col).strip().lower() not in dimension_names
            and not str(col).strip().lower().endswith(("_id", "_key", "_index"))
        ]
        return measures[0] if measures else numeric_columns[0]

    @staticmethod
    def _is_additive_metric(column):
        name = str(column).strip().lower()
        non_additive_tokens = (
            "avg", "average", "mean", "rate", "percent", "percentage",
            "ratio", "min", "minimum", "max", "maximum", "median",
        )
        return not any(token in name for token in non_additive_tokens)

    # -----------------------------------------------------
    # ENTITY
    # -----------------------------------------------------

    @staticmethod
    def _find_entity_column(
        df,
        metric_col
    ):

        temporal_names = {
            "date", "datetime", "timestamp", "time", "year", "month",
            "quarter", "day", "week", "order_date", "created_at",
            "updated_at", "period",
        }
        candidates = [
            col
            for col in df.columns
            if col != metric_col
            and not pd.api.types.is_numeric_dtype(
                df[col]
            )
            and not pd.api.types.is_datetime64_any_dtype(df[col])
            and str(col).strip().lower() not in temporal_names
            and not any(
                token in str(col).strip().lower()
                for token in ("date", "timestamp", "datetime")
            )
        ]

        if candidates:
            return candidates[0]

        return None

    # -----------------------------------------------------
    # FRIENDLY NAMES
    # -----------------------------------------------------

    @staticmethod
    def _friendly_entity(
        column
    ):

        col = str(column).lower()

        mapping = {
            "patientid": "Patient",
            "patient_id": "Patient",
            "customer_name": "Customer",
            "customer_id": "Customer",
            "product_name": "Product",
            "region": "Region",
            "department": "Department",
            "diagnosis": "Diagnosis",
            "hospital": "Hospital",
            "hospital_code": "Hospital",
            "transaction_id": "Transaction",
            "account_id": "Account",
        }

        if col in mapping:
            return mapping[col]

        return (
            str(column)
            .replace("_", " ")
            .title()
        )

    @staticmethod
    def _friendly_metric(
        column
    ):

        return (
            str(column)
            .replace("total_", "")
            .replace("_", " ")
            .lower()
        )

    @staticmethod
    def _format(
        value,
        column
    ):
        # Keep values currency-neutral because datasets can use different units
        # and currencies, and the query result does not carry reliable currency metadata.
        return f"{value:,.2f}"
