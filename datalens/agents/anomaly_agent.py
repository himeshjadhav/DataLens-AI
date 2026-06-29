from utils.logger import setup_logger

logger = setup_logger(__name__)


class AnomalyAgent:

    def detect(self, df):

        if df is None or df.empty:
            return []

        try:

            numeric_col = df.columns[1]

            values = df[numeric_col]

            mean = values.mean()
            std = values.std()

            anomalies = []

            if std == 0:
                return anomalies

            for _, row in df.iterrows():

                z_score = abs(
                    (row[numeric_col] - mean) / std
                )

                if z_score > 2:

                    anomalies.append({

                        "entity": str(
                            row[df.columns[0]]
                        ),

                        "value": float(
                            row[numeric_col]
                        ),

                        "z_score": round(
                            z_score,
                            2
                        )

                    })

            logger.info(
                f"Anomaly Agent detected {len(anomalies)} anomalies"
            )

            return anomalies

        except Exception as e:

            logger.error(
                f"Anomaly detection failed: {e}"
            )

            return []