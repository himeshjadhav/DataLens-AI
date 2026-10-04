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

            values = pd.to_numeric(
                df[metric_col],
                errors="coerce"
            )

            clean_values = values.dropna()

            if len(clean_values) < 3:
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

            for index, value in values.items():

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
                    value < lower_bound
                    or value > upper_bound
                )

                # -------------------------------------------------
                # ANOMALY DECISION
                # -------------------------------------------------

                if abs_z > 2 or iqr_anomaly:

                    # -------------------------------------------------
                    # ENTITY
                    # -------------------------------------------------

                    if entity_col:

                        entity = str(
                            df.loc[
                                index,
                                entity_col
                            ]
                        )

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

                    if mean != 0:

                        deviation_pct = (
                            abs(
                                (value - mean)
                                / mean
                            ) * 100
                        )

                    else:

                        deviation_pct = 0

                    # -------------------------------------------------
                    # EXPLANATION
                    # -------------------------------------------------

                    explanation = (
                        f"{entity} has a {direction.lower()} "
                        f"{metric_col} value of "
                        f"{value:,.2f}, which is "
                        f"{deviation_pct:.1f}% away from "
                        f"the average."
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

                        "deviation_pct": round(
                            deviation_pct,
                            2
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

        return numeric_columns[-1]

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

        # Fallback to first categorical column

        for col in df.columns:

            if col == metric_col:
                continue

            if not pd.api.types.is_numeric_dtype(
                df[col]
            ):

                return col

        return None