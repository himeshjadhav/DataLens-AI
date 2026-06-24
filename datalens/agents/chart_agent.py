from utils.logger import setup_logger

logger = setup_logger(__name__)


class ChartAgent:

    def generate(self, df, question: str):

        if df is None or df.empty:
            return None

        if len(df.columns) < 2:
            return None

        x_col = str(df.columns[0])
        y_col = str(df.columns[1])

        labels = df[x_col].astype(str).tolist()

        values = []

        for value in df[y_col]:
            try:
                values.append(float(value))
            except:
                values.append(0)

        q = question.lower()

        chart_type = "bar"

        if any(
            word in q
            for word in [
                "trend",
                "monthly",
                "daily",
                "over time",
                "growth"
            ]
        ):
            chart_type = "line"

        elif any(
            word in q
            for word in [
                "share",
                "distribution",
                "percentage",
                "market share"
            ]
        ):
            chart_type = "pie"

        elif any(
            word in q
            for word in [
                "correlation",
                "relationship",
                "scatter"
            ]
        ):
            chart_type = "scatter"

        chart_data = {
            "labels": labels,
            "values": values,
            "dataset_label": y_col,
            "chart_type": chart_type,
            "x_column": x_col,
            "y_column": y_col,
        }

        logger.info(
            f"Chart Agent selected {chart_type}"
        )

        return chart_data