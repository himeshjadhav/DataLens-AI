from utils.logger import setup_logger

logger = setup_logger(__name__)


class KPIAgent:

    def generate(self, df):

        if df is None or df.empty:
            return []

        try:

            kpis = []

            first_col = str(df.columns[0])
            second_col = str(df.columns[1])

            metric_name = (
                second_col
                .replace("total_", "")
                .replace("_", " ")
                .title()
            )

            kpis.append({
                "label": f"Total {metric_name}",
                "value": round(df[second_col].sum(), 2)
            })

            kpis.append({
                "label": f"Highest {metric_name}",
                "value": round(df[second_col].max(), 2)
            })

            kpis.append({
                "label": f"Top {first_col.replace('_',' ').title()}",
                "value": str(
                    df.iloc[
                        df[second_col].idxmax()
                    ][first_col]
                )
            })

            kpis.append({
                "label": f"Average {metric_name}",
                "value": round(
                    df[second_col].mean(),
                    2
                )
            })

            logger.info(
                "KPI Agent generated KPIs"
            )

            return kpis

        except Exception as e:

            logger.error(
                f"KPI generation failed: {e}"
            )

            return []