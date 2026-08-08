import pandas as pd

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

            numeric_columns = list(
                df.select_dtypes(
                    include="number"
                ).columns
            )

            if not numeric_columns:

                return [
                    "Review the categorical "
                    "distribution and identify "
                    "areas requiring further analysis."
                ]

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

            recommendations = []

            entity_col = self._find_entity_column(
                df,
                metric_col
            )

            # -------------------------------------------------
            # SINGLE VALUE
            # -------------------------------------------------

            if len(df) == 1:

                recommendations.append(
                    "Use the reported KPI as a "
                    "baseline and monitor it over time "
                    "to identify meaningful changes."
                )

                if anomalies:

                    recommendations.append(
                        "Investigate the detected anomalies "
                        "before making operational decisions."
                    )

                logger.info(
                    "Recommendation Agent generated recommendations"
                )

                return recommendations

            # -------------------------------------------------
            # TOP ENTITY
            # -------------------------------------------------

            if entity_col:

                top_index = values.idxmax()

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

                total = float(
                    values.sum()
                )

                contribution = (
                    top_value / total * 100
                ) if total else 0

                entity_name = (
                    self._friendly_entity(
                        entity_col
                    )
                )

                recommendations.append(
                    f"Prioritize monitoring and "
                    f"learning from the top-performing "
                    f"{entity_name.lower()} "
                    f"'{top_name}'."
                )

                if contribution >= 50:

                    recommendations.append(
                        "Performance is highly concentrated; "
                        "diversify across additional entities "
                        "to reduce dependency risk."
                    )

                elif contribution >= 30:

                    recommendations.append(
                        "Monitor concentration levels and "
                        "identify additional entities that "
                        "can improve overall performance."
                    )

                else:

                    recommendations.append(
                        "Performance is relatively distributed; "
                        "continue monitoring for emerging "
                        "leaders and underperformers."
                    )

            # -------------------------------------------------
            # METRIC-SPECIFIC
            # -------------------------------------------------

            metric = str(
                metric_col
            ).lower()

            if "profit" in metric:

                recommendations.append(
                    "Review pricing, operating costs, "
                    "and low-margin segments to identify "
                    "profit improvement opportunities."
                )

            elif any(
                word in metric
                for word in [
                    "sales",
                    "revenue",
                    "amount",
                    "billing",
                    "deposit",
                    "cost",
                ]
            ):

                recommendations.append(
                    "Monitor the strongest and weakest "
                    "segments and prioritize actions "
                    "that improve the overall financial metric."
                )

            elif (
                "stay" in metric
                or "length" in metric
            ):

                recommendations.append(
                    "Investigate unusually high or low "
                    "length-of-stay values and compare "
                    "them across departments or admission groups."
                )

            elif (
                "count" in metric
                or "number" in metric
            ):

                recommendations.append(
                    "Monitor changes in population or "
                    "record volume over time and investigate "
                    "unexpected spikes or declines."
                )

            # -------------------------------------------------
            # ANOMALIES
            # -------------------------------------------------

            if anomalies:

                recommendations.append(
                    f"Investigate the {len(anomalies)} "
                    "detected anomalous observations "
                    "before drawing conclusions."
                )

            # -------------------------------------------------
            # ROOT CAUSE
            # -------------------------------------------------

            if root_cause:

                recommendations.append(
                    "Use the root-cause findings to "
                    "prioritize the dimensions with the "
                    "largest measurable impact."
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

    @staticmethod
    def _friendly_entity(
        column
    ):

        mapping = {
            "patientid": "patient",
            "patient_id": "patient",
            "customer_name": "customer",
            "customer_id": "customer",
            "product_name": "product",
            "department": "department",
            "diagnosis": "diagnosis",
            "region": "region",
            "hospital_code": "hospital",
        }

        key = str(column).lower()

        return mapping.get(
            key,
            str(column)
            .replace("_", " ")
            .lower()
        )