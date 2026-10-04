import pandas as pd
import numpy as np

from utils.logger import setup_logger


logger = setup_logger(__name__)


class ForecastAgent:

    def generate(
        self,
        df: pd.DataFrame,
        question: str,
        date_column: str = None,
        metric_column: str = None,
        periods: int = 6,
    ):
        """
        Generate a time-series forecast from historical data.

        Parameters
        ----------
        df : pandas.DataFrame
            Original dataset.

        question : str
            User's forecasting question.

        date_column : str
            Date/time column.

        metric_column : str
            Numeric metric to forecast.

        periods : int
            Number of future periods.
        """

        if df is None or df.empty:
            return None

        # -------------------------------------------------
        # DETECT DATE COLUMN
        # -------------------------------------------------

        if not date_column:
            date_column = self._find_date_column(df)

        if not date_column:
            logger.warning(
                "Forecast Agent could not find date column"
            )
            return None

        # -------------------------------------------------
        # DETECT METRIC
        # -------------------------------------------------

        if not metric_column:
            metric_column = self._choose_metric(df)

        if not metric_column:
            logger.warning(
                "Forecast Agent could not find metric column"
            )
            return None

        # -------------------------------------------------
        # PREPARE DATA
        # -------------------------------------------------

        data = df[[date_column, metric_column]].copy()

        data[date_column] = pd.to_datetime(
            data[date_column],
            errors="coerce"
        )

        data[metric_column] = pd.to_numeric(
            data[metric_column],
            errors="coerce"
        )

        data = data.dropna()

        if data.empty:
            return None

        # -------------------------------------------------
        # MONTHLY AGGREGATION
        # -------------------------------------------------

        monthly = (
            data
            .set_index(date_column)[metric_column]
            .resample("ME")
            .sum()
            .reset_index()
        )

        if len(monthly) < 3:
            logger.warning(
                "Not enough historical data for forecasting"
            )
            return None

        # -------------------------------------------------
        # SIMPLE TREND FORECAST
        # -------------------------------------------------

        y = monthly[metric_column].values.astype(float)

        x = np.arange(len(y))

        # Linear trend
        slope, intercept = np.polyfit(
            x,
            y,
            1
        )

        future_x = np.arange(
            len(y),
            len(y) + periods
        )

        forecast_values = (
            intercept +
            slope * future_x
        )

        # Prevent unrealistic negative forecasts
        forecast_values = np.maximum(
            forecast_values,
            0
        )

        # -------------------------------------------------
        # FUTURE DATES
        # -------------------------------------------------

        last_date = monthly[date_column].iloc[-1]

        future_dates = pd.date_range(
            start=last_date + pd.offsets.MonthEnd(1),
            periods=periods,
            freq="ME"
        )

        forecast_df = pd.DataFrame({
            "date": future_dates,
            "forecast": forecast_values
        })

        # -------------------------------------------------
        # COMBINED CHART DATA
        # -------------------------------------------------

        labels = (
            monthly[date_column]
            .dt.strftime("%Y-%m")
            .tolist()
        )

        values = (
            monthly[metric_column]
            .round(2)
            .tolist()
        )

        forecast_labels = (
            forecast_df["date"]
            .dt.strftime("%Y-%m")
            .tolist()
        )

        forecast_values_list = (
            forecast_df["forecast"]
            .round(2)
            .tolist()
        )

        chart_labels = (
            labels +
            forecast_labels
        )

        chart_values = (
            values +
            forecast_values_list
        )

        logger.info(
            f"Forecast Agent generated "
            f"{periods} future periods for {metric_column}"
        )

        return {
            "metric": metric_column,
            "date_column": date_column,
            "periods": periods,

            "historical": {
                "labels": labels,
                "values": values,
            },

            "forecast": {
                "labels": forecast_labels,
                "values": forecast_values_list,
            },

            "chart": {
                "labels": chart_labels,
                "values": chart_values,
                "dataset_label": f"{metric_column} Forecast",
                "chart_type": "line",
                "x_column": date_column,
                "y_column": metric_column,
            },

            "summary": (
                f"Forecast generated for {metric_column} "
                f"for the next {periods} months."
            ),
        }

    # =====================================================
    # DATE COLUMN DETECTION
    # =====================================================

    def _find_date_column(self, df):

        preferred = [
            "order_date",
            "date",
            "transaction_date",
            "sales_date",
            "invoice_date",
            "created_at",
            "timestamp",
        ]

        columns_lower = {
            str(col).lower(): col
            for col in df.columns
        }

        for column in preferred:

            if column in columns_lower:
                return columns_lower[column]

        # Fallback: inspect columns
        for column in df.columns:

            try:

                converted = pd.to_datetime(
                    df[column],
                    errors="coerce"
                )

                if converted.notna().mean() > 0.7:
                    return column

            except Exception:
                continue

        return None

    # =====================================================
    # METRIC DETECTION
    # =====================================================

    def _choose_metric(self, df):

        preferred = [
            "sales",
            "revenue",
            "profit",
            "amount",
            "total_sales",
            "total_revenue",
            "billing_amount",
            "quantity",
        ]

        columns_lower = {
            str(col).lower(): col
            for col in df.columns
        }

        for metric in preferred:

            if metric in columns_lower:

                column = columns_lower[metric]

                if pd.api.types.is_numeric_dtype(
                    df[column]
                ):
                    return column

        numeric_columns = (
            df
            .select_dtypes(include=np.number)
            .columns
            .tolist()
        )

        if numeric_columns:
            return numeric_columns[0]

        return None