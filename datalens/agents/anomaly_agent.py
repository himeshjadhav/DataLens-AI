import pandas as pd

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
            )

            clean_values = values.dropna()

            # Need at least two values for variance
            if len(clean_values) < 2:
                return []

            mean = float(
                clean_values.mean()
            )

            std = float(
                clean_values.std()
            )

            if std == 0:
                return []

            entity_col = self._find_entity_column(
                df,
                metric_col
            )

            anomalies = []

            for index, value in values.items():

                if pd.isna(value):
                    continue

                z_score = abs(
                    (float(value) - mean)
                    / std
                )

                if z_score > 2:

                    if entity_col:

                        entity = str(
                            df.loc[
                                index,
                                entity_col
                            ]
                        )

                    else:

                        entity = str(index)

                    anomalies.append({
                        "entity": entity,
                        "value": float(value),
                        "z_score": round(
                            z_score,
                            2
                        ),
                        "metric": str(
                            metric_col
                        ),
                    })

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