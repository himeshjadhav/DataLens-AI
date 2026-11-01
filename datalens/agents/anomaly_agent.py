import pandas as pd
import numpy as np

from utils.logger import setup_logger


logger = setup_logger(__name__)


class AnomalyAgent:

    def detect(
        self,
        df
    ):

        if df is None or df.empty:
            return []

        try:

            # =====================================================
            # NUMERIC COLUMNS
            # =====================================================

            numeric_columns = list(
                df.select_dtypes(
                    include="number"
                ).columns
            )

            if not numeric_columns:
                return []

            # =====================================================
            # SELECT BEST METRIC
            # =====================================================

            metric_col = self._choose_metric(
                df,
                numeric_columns
            )
            if metric_col is None:
                return []

            values = pd.to_numeric(
                df[metric_col],
                errors="coerce"
            )

            clean_values = values.dropna()

            # Very small result sets do not provide a stable anomaly baseline.
            if len(clean_values) < 5:
                return []

            # =====================================================
            # STATISTICAL BASELINE
            # =====================================================

            mean = float(
                clean_values.mean()
            )

            std = float(
                clean_values.std()
            )

            if std == 0 or np.isnan(std):
                return []

            # =====================================================
            # IQR BASELINE
            # =====================================================

            q1 = float(
                clean_values.quantile(0.25)
            )

            q3 = float(
                clean_values.quantile(0.75)
            )

            iqr = q3 - q1

            lower_bound = (
                q1 - 1.5 * iqr
            )

            upper_bound = (
                q3 + 1.5 * iqr
            )

            # =====================================================
            # FIND ENTITY
            # =====================================================

            entity_col = self._find_entity_column(
                df,
                metric_col
            )

            anomalies = []

            # =====================================================
            # DETECT ANOMALIES
            # =====================================================

            for position, (index, value) in enumerate(values.items()):

                if pd.isna(value):
                    continue

                value = float(value)

                # -------------------------------------------------
                # Z-SCORE
                # -------------------------------------------------

                z_score = (
                    (value - mean)
                    / std
                )

                abs_z = abs(z_score)

                # -------------------------------------------------
                # IQR CHECK
                # -------------------------------------------------

                iqr_anomaly = (
                    iqr > 0
                    and len(clean_values) >= 8
                    and (value < lower_bound or value > upper_bound)
                )

                # -------------------------------------------------
                # ANOMALY DECISION
                # -------------------------------------------------

                if abs_z >= 3 or iqr_anomaly:

                    # -------------------------------------------------
                    # ENTITY
                    # -------------------------------------------------

                    if entity_col:

                        entity = str(df.iloc[position][entity_col])

                    else:

                        entity = str(index)

                    # -------------------------------------------------
                    # DIRECTION
                    # -------------------------------------------------

                    direction = (
                        "High"
                        if z_score > 0
                        else "Low"
                    )

                    # -------------------------------------------------
                    # SEVERITY
                    # -------------------------------------------------

                    if abs_z >= 3:

                        severity = "Critical"

                    elif abs_z >= 2.5:

                        severity = "High"

                    else:

                        severity = "Moderate"

                    # -------------------------------------------------
                    # DEVIATION
                    # -------------------------------------------------

                    deviation = abs(value - mean)
                    deviation_pct = (
                        deviation / abs(mean) * 100
                        if mean > 0
                        else None
                    )

                    # -------------------------------------------------
                    # EXPLANATION
                    # -------------------------------------------------

                    if deviation_pct is None:
                        deviation_text = (
                            f"which differs from the average by {deviation:,.2f}. "
                            "A percentage deviation is unavailable because the baseline "
                            "average is zero or negative."
                        )
                    else:
                        deviation_text = (
                            f"which is {deviation_pct:.1f}% away from the average."
                        )
                    explanation = (
                        f"{entity} has a {direction.lower()} {metric_col} value of "
                        f"{value:,.2f}, {deviation_text}"
                    )

                    # -------------------------------------------------
                    # RESULT
                    # -------------------------------------------------

                    anomalies.append({

                        "entity": entity,

                        "value": value,

                        "z_score": round(
                            abs_z,
                            2
                        ),

                        "metric": str(
                            metric_col
                        ),

                        "direction": direction,

                        "severity": severity,

                        "deviation_pct": (
                            round(deviation_pct, 2)
                            if deviation_pct is not None
                            else None
                        ),

                        "explanation": explanation,

                    })

            # =====================================================
            # SORT BY SEVERITY / Z-SCORE
            # =====================================================

            severity_rank = {
                "Critical": 3,
                "High": 2,
                "Moderate": 1
            }

            anomalies.sort(
                key=lambda x: (
                    severity_rank.get(
                        x["severity"],
                        0
                    ),
                    x["z_score"]
                ),
                reverse=True
            )

            # =====================================================
            # LIMIT RESULTS
            # =====================================================

            anomalies = anomalies[:10]

            logger.info(
                "Anomaly Agent detected "
                f"{len(anomalies)} anomalies"
            )

            return anomalies

        except Exception as e:

            logger.error(
                f"Anomaly detection failed: {e}"
            )

            return []

    # =============================================================
    # METRIC SELECTION
    # =============================================================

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

            "quantity",

            "discount",

        ]

        for preferred_name in preferred:

            for col in numeric_columns:

                if (
                    str(col).lower()
                    == preferred_name
                ):

                    return col

        for col in numeric_columns:
            if str(col).strip().lower().startswith(
                ("total_", "sum_", "avg_", "average_", "count_")
            ):
                return col

        dimension_names = {
            "year", "month", "quarter", "day", "week", "hour",
            "index", "row_number", "ordinal",
        }
        metric_candidates = [
            col for col in numeric_columns
            if str(col).strip().lower() not in dimension_names
            and not str(col).strip().lower().endswith(("_id", "_key", "_index"))
            and not any(
                token in str(col).strip().lower()
                for token in ("date", "time", "timestamp")
            )
        ]
        return metric_candidates[0] if metric_candidates else None

    # =============================================================
    # ENTITY DETECTION
    # =============================================================

    @staticmethod
    def _find_entity_column(
        df,
        metric_col
    ):

        # Prefer meaningful business entities

        preferred_entities = [

            "customer_name",

            "customer",

            "product_name",

            "product",

            "region",

            "category",

            "sub_category",

            "department",

            "hospital",

            "doctor",

            "patient",

            "vendor",

            "account",

        ]

        for preferred in preferred_entities:

            for col in df.columns:

                if col == metric_col:
                    continue

                if (
                    str(col).lower()
                    == preferred
                ):

                    if not pd.api.types.is_numeric_dtype(
                        df[col]
                    ):

                        return col

        # Fallback to a non-temporal categorical field.

        for col in df.columns:

            if col == metric_col:
                continue

            if not pd.api.types.is_numeric_dtype(
                df[col]
            ):
                if pd.api.types.is_datetime64_any_dtype(df[col]):
                    continue
                name = str(col).strip().lower()
                if any(
                    token in name
                    for token in ("date", "time", "timestamp", "period")
                ):
                    continue

                return col

        return None
