
"""
DataLens AI — Chart Agent

Responsible for:
- Selecting the appropriate chart type
- Building chart-ready data
- Preserving percentage/rate values correctly
- Generating multiple relevant charts
- Generating chart metadata

Important:
Percentage values such as 20.63 are already percentage points.
They must NOT be multiplied by 100 again.
"""

import math
import pandas as pd

from utils.logger import setup_logger
from utils.llm_client import generate_response


logger = setup_logger(__name__)


class ChartAgent:

    def __init__(self):
        pass

    # =========================================================
    # MAIN - GENERATE ONE CHART
    # =========================================================

    def generate(
        self,
        df: pd.DataFrame,
        question: str,
        parsed_intent: dict = None,
    ):

        empty_chart = {
            "labels": [],
            "values": [],
            "dataset_label": "",
            "chart_type": "bar",
            "value_format": "number",
        }

        if df is None or df.empty:
            return empty_chart

        try:

            chart_type = self._detect_chart_type(
                question=question,
                parsed_intent=parsed_intent,
            )

            if (
                isinstance(parsed_intent, dict)
                and str(parsed_intent.get("intent", "")).lower() == "trend"
            ):
                trend_chart = self._build_trend_chart(
                    df=df,
                    question=question,
                    parsed_intent=parsed_intent,
                )
                if self._is_valid_chart(trend_chart):
                    logger.info("Chart Agent selected a time-series chart")
                    return trend_chart

            chart_data = self._build_chart_data(
                df=df,
                chart_type=chart_type,
                question=question,
            )

            logger.info(
                f"Chart Agent selected {chart_type}"
            )

            return chart_data

        except Exception as e:

            logger.error(
                f"Chart Agent failed: {e}"
            )

            return empty_chart

    def _build_trend_chart(self, df, question: str, parsed_intent: dict):
        """Build chronological time-series data, with one series per group."""
        if df is None or df.empty:
            return None

        time_column = next(
            (
                column for column in df.columns
                if pd.api.types.is_datetime64_any_dtype(df[column])
                or self._is_temporal_column(column)
            ),
            None,
        )
        numeric_columns = df.select_dtypes(include=["number"]).columns.tolist()
        if time_column is None or not numeric_columns:
            return None

        requested_metric = self._normalize_name(parsed_intent.get("metric", ""))

        def metric_name(column):
            name = self._normalize_name(column)
            for prefix in ("sum ", "avg ", "mean ", "count ", "min ", "max "):
                if name.startswith(prefix):
                    return name[len(prefix):]
            return name

        value_column = next(
            (
                column for column in numeric_columns
                if requested_metric and metric_name(column) == requested_metric
            ),
            numeric_columns[0],
        )

        requested_dimensions = parsed_intent.get("dimensions", []) or []
        if isinstance(requested_dimensions, str):
            requested_dimensions = [requested_dimensions]
        requested_names = {self._normalize_name(value) for value in requested_dimensions}
        dimension_columns = [
            column for column in df.columns
            if column != time_column
            and column != value_column
            and self._normalize_name(column) in requested_names
        ]
        if not dimension_columns:
            dimension_columns = [
                column for column in df.columns
                if column != time_column and column != value_column
                and (
                    pd.api.types.is_object_dtype(df[column])
                    or pd.api.types.is_string_dtype(df[column])
                    or isinstance(df[column].dtype, pd.CategoricalDtype)
                )
            ]

        granularity = self._time_granularity(question, parsed_intent)
        working = df[[time_column, *dimension_columns, value_column]].copy()
        working["__time"] = pd.to_datetime(working[time_column], errors="coerce")
        working["__value"] = pd.to_numeric(working[value_column], errors="coerce")
        working = working.dropna(subset=["__time", "__value"])
        if working.empty:
            return None

        if granularity == "month":
            working["__time"] = working["__time"].dt.to_period("M").dt.to_timestamp()
            time_format = "%Y-%m"
        elif granularity == "quarter":
            working["__time"] = working["__time"].dt.to_period("Q").dt.to_timestamp()
            time_format = "%Y-Q"  # Quarter number is appended below.
        elif granularity == "year":
            working["__time"] = working["__time"].dt.to_period("Y").dt.to_timestamp()
            time_format = "%Y"
        elif granularity == "week":
            working["__time"] = working["__time"].dt.to_period("W").dt.start_time
            time_format = "%Y-%m-%d"
        else:
            working["__time"] = working["__time"].dt.normalize()
            time_format = "%Y-%m-%d"

        labels_dt = sorted(working["__time"].dropna().unique())
        labels = [pd.Timestamp(value).strftime(time_format) for value in labels_dt]
        if granularity == "quarter":
            labels = [
                f"{pd.Timestamp(value).year}-Q{pd.Timestamp(value).quarter}"
                for value in labels_dt
            ]

        if dimension_columns:
            working["__group"] = working[dimension_columns].fillna("Unknown").astype(str).agg(" · ".join, axis=1)
            totals = working.groupby("__group")["__value"].sum().sort_values(ascending=False)
            group_names = totals.index.tolist()[:12]
            series = []
            for group_index, group_name in enumerate(group_names):
                grouped = (
                    working.loc[working["__group"] == group_name]
                    .groupby("__time")["__value"].sum()
                )
                series.append({
                    "key": f"series_{group_index}",
                    "name": str(group_name),
                    "values": [float(grouped.get(timestamp, 0.0)) for timestamp in labels_dt],
                })
        else:
            grouped = working.groupby("__time")["__value"].sum()
            series = [{
                "key": "series_0",
                "name": str(value_column),
                "values": [float(grouped.get(timestamp, 0.0)) for timestamp in labels_dt],
            }]

        aggregate_values = [
            sum(values[index] for values in (item["values"] for item in series))
            for index in range(len(labels))
        ]
        normalized_value = self._normalize_name(value_column)
        is_percentage = any(
            token in normalized_value for token in ("rate", "percent", "percentage")
        )
        return {
            "labels": labels,
            "values": aggregate_values,
            "series": series,
            "dataset_label": str(value_column),
            "chart_type": "line",
            "value_format": "percentage" if is_percentage else "number",
            "title": str(question or "Trend").strip().capitalize(),
            "x_axis_label": time_column,
        }

    @staticmethod
    def _time_granularity(question: str, parsed_intent: dict = None) -> str:
        configured = str((parsed_intent or {}).get("trend_granularity", "")).lower()
        if configured in {"day", "week", "month", "quarter", "year"}:
            return configured
        text = str(question or "").lower()
        for grain, terms in (
            ("quarter", ("quarterly", "by quarter", "per quarter")),
            ("month", ("monthly", "by month", "per month", "month over month")),
            ("week", ("weekly", "by week", "per week", "week over week")),
            ("year", ("yearly", "annually", "by year", "per year", "year over year")),
            ("day", ("daily", "by day", "per day")),
        ):
            if any(term in text for term in terms):
                return grain
        return "month" if "trend" in text else "day"

    # =========================================================
    # GENERATE MULTIPLE RELEVANT CHARTS
    # =========================================================

    def generate_multiple(
        self,
        df: pd.DataFrame,
        question: str,
        parsed_intent: dict = None,
        primary_chart: dict = None,
        max_charts: int = 4,
        source_df: pd.DataFrame = None,
    ):
        """
        Generate up to max_charts useful chart configurations.

        `df` is the SQL result. `source_df` is the original dataset.
        When SQL returns an aggregate (for example, top 5 products),
        supplementary charts are calculated from the original dataset
        using the same requested metric and relevant dimensions.

        No values are fabricated. If the source dataset cannot support
        another meaningful chart, fewer charts are returned.
        """
        if df is None or df.empty:
            return []

        try:
            parsed_intent = parsed_intent if isinstance(parsed_intent, dict) else {}
            max_charts = max(1, min(int(max_charts), 4))

            # Keep the primary SQL-result chart exactly as generated.
            if primary_chart is None:
                primary_chart = self.generate(
                    df=df,
                    question=question,
                    parsed_intent=parsed_intent,
                )

            if not self._is_valid_chart(primary_chart):
                return []

            charts = [dict(primary_chart)]
            if max_charts == 1:
                return charts

            # Resolve the requested raw metric. SQL aliases such as
            # sum_sales / avg_profit are mapped back to sales / profit.
            requested_metrics = (
                parsed_intent.get("metrics")
                or parsed_intent.get("measures")
                or parsed_intent.get("metric")
                or []
            )
            if isinstance(requested_metrics, str):
                requested_metrics = [requested_metrics]
            if not isinstance(requested_metrics, list):
                requested_metrics = []

            primary_label = primary_chart.get("dataset_label")
            metric_candidates = list(requested_metrics)
            if primary_label:
                metric_candidates.append(primary_label)

            for candidate in list(metric_candidates):
                normalized = self._normalize_name(candidate)
                for prefix in ("sum ", "avg ", "mean ", "count ", "min ", "max "):
                    if normalized.startswith(prefix):
                        metric_candidates.append(normalized[len(prefix):])
                        break

            raw_metric = None
            raw_numeric_columns = (
                source_df.select_dtypes(include=["number"]).columns.tolist()
                if isinstance(source_df, pd.DataFrame) and not source_df.empty
                else []
            )
            for candidate in metric_candidates:
                candidate_name = self._normalize_name(candidate)
                match = next(
                    (
                        col for col in raw_numeric_columns
                        if self._normalize_name(col) == candidate_name
                    ),
                    None,
                )
                if match is not None:
                    raw_metric = match
                    break

            # Use the original dataset to add useful breakdowns for an
            # aggregate SQL result. Keep the same metric so the charts
            # remain relevant to the user's question.
            if raw_metric is not None and isinstance(source_df, pd.DataFrame):
                raw_charts = self._build_supplementary_charts(
                    source_df=source_df,
                    metric_col=raw_metric,
                    question=question,
                    parsed_intent=parsed_intent,
                    primary_chart=primary_chart,
                    max_charts=max_charts - len(charts),
                )
                charts.extend(raw_charts)

            # If the original dataset was not supplied or could not produce
            # enough charts, use only additional meaningful combinations
            # present in the SQL result. Never duplicate the primary chart.
            if len(charts) < max_charts:
                numeric_columns = [
                    col for col in df.select_dtypes(include=["number"]).columns
                    if not self._is_identifier_column(col)
                ]
                dimension_columns = []

                for col in df.columns:
                    if self._is_identifier_column(col):
                        continue
                    series = df[col]
                    if (
                        pd.api.types.is_datetime64_any_dtype(series)
                        or pd.api.types.is_object_dtype(series)
                        or pd.api.types.is_string_dtype(series)
                        or isinstance(series.dtype, pd.CategoricalDtype)
                    ):
                        unique_count = series.nunique(dropna=True)
                        if 2 <= unique_count <= 50:
                            dimension_columns.append(col)

                requested_dimensions = parsed_intent.get("dimensions", []) or []
                if isinstance(requested_dimensions, str):
                    requested_dimensions = [requested_dimensions]

                requested_names = {
                    self._normalize_name(item) for item in requested_dimensions
                }
                preferred_dimensions = [
                    col for col in dimension_columns
                    if self._normalize_name(col) in requested_names
                ]
                if preferred_dimensions:
                    dimension_columns = preferred_dimensions

                signatures = set()
                for chart in charts:
                    title = self._normalize_name(chart.get("title", ""))
                    signatures.add(title)

                for dimension in dimension_columns:
                    for metric in numeric_columns:
                        if len(charts) >= max_charts:
                            break
                        signature = (
                            self._normalize_name(dimension),
                            self._normalize_name(metric),
                        )
                        title = f"{metric} by {dimension}"
                        if self._normalize_name(title) in signatures:
                            continue

                        chart_type = (
                            "line" if self._is_temporal_column(dimension) else "bar"
                        )
                        chart = self._build_chart_data(
                            df=df,
                            chart_type=chart_type,
                            question=question,
                            label_col=dimension,
                            value_col=metric,
                        )
                        if not self._is_valid_chart(chart):
                            continue

                        chart["title"] = title
                        charts.append(chart)
                        signatures.add(self._normalize_name(title))

                    if len(charts) >= max_charts:
                        break

            logger.info(f"Chart Agent generated {len(charts)} chart(s)")
            return charts[:max_charts]

        except Exception as e:
            logger.error(f"Multiple chart generation failed: {e}")
            return [primary_chart] if self._is_valid_chart(primary_chart) else []

    def _build_supplementary_charts(
        self,
        source_df: pd.DataFrame,
        metric_col,
        question: str,
        parsed_intent: dict,
        primary_chart: dict,
        max_charts: int,
    ):
        """Build additional metric-by-dimension charts from the raw dataset."""
        if max_charts <= 0 or source_df is None or source_df.empty:
            return []

        aggregation = str(parsed_intent.get("aggregation") or "sum").lower()
        aggregation_map = {
            "sum": "sum",
            "total": "sum",
            "avg": "mean",
            "average": "mean",
            "mean": "mean",
            "min": "min",
            "minimum": "min",
            "max": "max",
            "maximum": "max",
        }
        agg_func = aggregation_map.get(aggregation, "sum")

        requested_dimensions = parsed_intent.get("dimensions", []) or []
        if isinstance(requested_dimensions, str):
            requested_dimensions = [requested_dimensions]
        primary_dimension_names = {
            self._normalize_name(item) for item in requested_dimensions
        }

        # Also identify the dimension represented by the primary SQL chart.
        primary_title = self._normalize_name(primary_chart.get("title", ""))
        for dimension in source_df.columns:
            normalized = self._normalize_name(dimension)
            if normalized and normalized in primary_title:
                primary_dimension_names.add(normalized)

        question_lower = str(question or "").lower()
        asks_for_time = any(
            word in question_lower
            for word in (
                "trend", "over time", "monthly", "daily", "weekly",
                "yearly", "by month", "by year", "by date",
            )
        )

        # Prefer common analytical dimensions, then use other valid
        # low-cardinality categorical columns as dataset-specific options.
        preferred_tokens = [
            "category", "sub category", "region", "segment", "department",
            "ship mode", "channel", "status", "type", "country", "state",
            "city", "class", "priority",
        ]

        candidates = []
        for col in source_df.columns:
            normalized = self._normalize_name(col)
            if self._is_identifier_column(col):
                continue
            if normalized == self._normalize_name(metric_col):
                continue
            if normalized in primary_dimension_names:
                continue

            series = source_df[col]
            is_datetime = (
                pd.api.types.is_datetime64_any_dtype(series)
                or self._is_temporal_column(col)
            )
            is_categorical = (
                pd.api.types.is_object_dtype(series)
                or pd.api.types.is_string_dtype(series)
                or isinstance(series.dtype, pd.CategoricalDtype)
                or pd.api.types.is_bool_dtype(series)
            )

            if is_datetime and not asks_for_time:
                continue
            if not (is_datetime or is_categorical):
                continue

            unique_count = series.nunique(dropna=True)
            if unique_count < 2 or unique_count > 50:
                continue

            rank = next(
                (
                    index for index, token in enumerate(preferred_tokens)
                    if token in normalized
                ),
                len(preferred_tokens),
            )
            candidates.append((rank, col, is_datetime))

        candidates.sort(key=lambda item: (item[0], str(item[1]).lower()))

        results = []
        seen_dimensions = set()
        primary_labels = {
            str(label).strip().lower()
            for label in primary_chart.get("labels", [])
        }

        for _, dimension, is_datetime in candidates:
            if len(results) >= max_charts:
                break
            if self._normalize_name(dimension) in seen_dimensions:
                continue
            seen_dimensions.add(self._normalize_name(dimension))

            working = source_df[[dimension, metric_col]].copy()
            working[metric_col] = pd.to_numeric(
                working[metric_col], errors="coerce"
            )
            working = working.dropna(subset=[metric_col])
            if working.empty:
                continue

            if is_datetime:
                parsed_dates = pd.to_datetime(
                    working[dimension], errors="coerce"
                )
                granularity = self._time_granularity(question, parsed_intent)
                if granularity == "quarter":
                    working[dimension] = parsed_dates.dt.to_period("Q").astype(str)
                elif granularity == "year":
                    working[dimension] = parsed_dates.dt.to_period("Y").astype(str)
                elif granularity == "week":
                    working[dimension] = parsed_dates.dt.to_period("W").astype(str)
                elif granularity == "day":
                    working[dimension] = parsed_dates.dt.strftime("%Y-%m-%d")
                else:
                    working[dimension] = parsed_dates.dt.to_period("M").astype(str)
                working = working[working[dimension] != "NaT"]

            if working.empty:
                continue

            try:
                if aggregation == "count":
                    grouped = working.groupby(
                        dimension, dropna=False
                    )[metric_col].count()
                else:
                    grouped = working.groupby(
                        dimension, dropna=False
                    )[metric_col].agg(agg_func)
            except Exception:
                continue

            grouped = grouped.replace([float("inf"), float("-inf")], pd.NA)
            grouped = grouped.dropna()
            if is_datetime:
                grouped = grouped.sort_index().tail(100)
            else:
                grouped = grouped.sort_values(ascending=False).head(10)
            if len(grouped) < 2:
                continue

            labels = [
                "N/A" if pd.isna(label) else str(label)
                for label in grouped.index.tolist()
            ]

            # Avoid charts that merely repeat the primary chart's exact
            # label set and metric values.
            if (
                len(labels) == len(primary_labels)
                and {label.lower() for label in labels} == primary_labels
            ):
                continue

            chart_type = "line" if is_datetime else "bar"
            chart = {
                "labels": labels,
                "values": [float(value) for value in grouped.tolist()],
                "dataset_label": str(metric_col),
                "chart_type": chart_type,
                "value_format": (
                    "percentage"
                    if any(
                        token in self._normalize_name(metric_col)
                        for token in ("rate", "percent", "percentage")
                    )
                    else "number"
                ),
                "title": f"{metric_col} by {dimension}",
                "source": "original_dataset",
            }
            if self._is_valid_chart(chart):
                results.append(chart)

        return results

    # =========================================================
    # CHART VALIDATION
    # =========================================================

    def _is_valid_chart(self, chart):

        if not isinstance(chart, dict):
            return False

        labels = chart.get("labels", [])
        values = chart.get("values", [])

        return (
            isinstance(labels, list)
            and isinstance(values, list)
            and len(labels) > 0
            and len(values) > 0
            and len(labels) == len(values)
        )

    # =========================================================
    # COLUMN NAME NORMALIZATION
    # =========================================================

    def _normalize_name(self, value):

        return (
            str(value)
            .lower()
            .replace("_", " ")
            .replace("-", " ")
            .strip()
        )

    # =========================================================
    # IDENTIFIER COLUMN DETECTION
    # =========================================================

    def _is_identifier_column(self, column):

        name = self._normalize_name(column)

        identifier_tokens = [
            "id",
            "uuid",
            "code",
            "index",
            "serial number",
            "record number",
        ]

        parts = name.split()

        if name in identifier_tokens:
            return True

        if any(
            token in parts
            for token in identifier_tokens
        ):
            return True

        return False

    # =========================================================
    # TEMPORAL COLUMN DETECTION
    # =========================================================

    def _is_temporal_column(self, column):

        name = self._normalize_name(column)

        temporal_keywords = [
            "date",
            "time",
            "month",
            "year",
            "week",
            "day",
            "quarter",
            "timestamp",
            "period",
        ]

        return any(
            keyword in name
            for keyword in temporal_keywords
        )

    # =========================================================
    # CHART TYPE DETECTION
    # =========================================================

    def _detect_chart_type(
        self,
        question: str,
        parsed_intent: dict = None,
    ) -> str:

        question_lower = (
            str(question)
            .lower()
            .strip()
        )

        parsed_intent = (
            parsed_intent
            if isinstance(parsed_intent, dict)
            else {}
        )

        intent = str(
            parsed_intent.get(
                "intent",
                ""
            )
        ).lower().strip()

        dimensions = (
            parsed_intent.get(
                "dimensions",
                []
            )
            or []
        )

        # =====================================================
        # 1. EXPLICIT INTENT
        # =====================================================

        if intent in {
            "compare",
            "top_n",
            "bottom_n",
        }:

            return "bar"

        if intent == "distribution":

            return "pie"

        if intent == "correlation":

            return "scatter"

        # A trend intent must keep its temporal axis even when the wording
        # also names a comparison dimension (for example, "trend by category").
        if intent == "trend":
            return "line"

        # =====================================================
        # 2. COMPARISON LANGUAGE
        # =====================================================

        comparison_phrases = [
            "compare",
            "comparison",
            "compare across",
            "compared across",
            "between departments",
            "across departments",
            "across categories",
            "across groups",
            "by department",
            "by category",
            "by group",
            "which is highest",
            "which is lowest",
            "highest",
            "lowest",
            "top ",
            "bottom ",
        ]

        if any(
            phrase in question_lower
            for phrase in comparison_phrases
        ):

            return "bar"

        # =====================================================
        # 3. DISTRIBUTION / SHARE
        # =====================================================

        distribution_phrases = [
            "distribution",
            "share",
            "market share",
            "percentage distribution",
            "proportion",
            "breakdown",
        ]

        if any(
            phrase in question_lower
            for phrase in distribution_phrases
        ):

            return "pie"

        # =====================================================
        # 4. TREND / TIME SERIES
        # =====================================================

        if intent == "trend":

            temporal_dimension_keywords = [
                "date",
                "time",
                "month",
                "year",
                "week",
                "day",
                "quarter",
                "timestamp",
                "period",
            ]

            has_temporal_dimension = any(
                any(
                    keyword in str(dimension).lower()
                    for keyword in temporal_dimension_keywords
                )
                for dimension in dimensions
            )

            explicit_time_phrases = [
                "over time",
                "trend over time",
                "growth over time",
                "trend",
            ]

            has_explicit_time_phrase = any(
                phrase in question_lower
                for phrase in explicit_time_phrases
            )

            if (
                has_temporal_dimension
                or has_explicit_time_phrase
            ):

                return "line"

            return "bar"

        # -----------------------------------------------------
        # EXPLICIT TEMPORAL PHRASES
        # -----------------------------------------------------

        explicit_temporal_phrases = [
            "over time",
            "trend over time",
            "growth over time",
            "sales trend",
            "revenue trend",
            "income trend",
            "performance trend",
            "trend by month",
            "trend by year",
            "trend by week",
            "trend by day",
            "monthly trend",
            "daily trend",
            "weekly trend",
            "yearly trend",
            "quarterly trend",
            "month over month",
            "year over year",
            "week over week",
        ]

        if any(
            phrase in question_lower
            for phrase in explicit_temporal_phrases
        ):

            return "line"

        # -----------------------------------------------------
        # GENERIC TEMPORAL REQUESTS
        # -----------------------------------------------------

        standalone_temporal_phrases = [
            "by month",
            "by year",
            "by week",
            "by day",
            "per month",
            "per year",
            "per week",
            "per day",
        ]

        if any(
            phrase in question_lower
            for phrase in standalone_temporal_phrases
        ):

            return "line"

        # =====================================================
        # 5. DEFAULT
        # =====================================================

        return "bar"

    # =========================================================
    # BUILD CHART DATA
    # =========================================================

    def _build_chart_data(
        self,
        df: pd.DataFrame,
        chart_type: str,
        question: str,
        label_col=None,
        value_col=None,
    ):

        empty_chart = {
            "labels": [],
            "values": [],
            "dataset_label": "",
            "chart_type": chart_type,
            "value_format": "number",
        }

        if df is None or df.empty:
            return empty_chart

        # -----------------------------------------------------
        # NUMERIC COLUMNS
        # -----------------------------------------------------

        numeric_cols = (
            df.select_dtypes(
                include=["number"]
            )
            .columns
            .tolist()
        )

        # -----------------------------------------------------
        # TEXT COLUMNS
        # -----------------------------------------------------

        text_cols = (
            df.select_dtypes(
                include=["object", "string"]
            )
            .columns
            .tolist()
        )

        if not numeric_cols:
            return empty_chart

        # -----------------------------------------------------
        # LABEL COLUMN
        # -----------------------------------------------------

        if label_col is not None:

            if label_col not in df.columns:
                return empty_chart

        elif text_cols:

            label_col = text_cols[0]

        else:

            label_col = df.columns[0]

        # -----------------------------------------------------
        # VALUE COLUMN
        # -----------------------------------------------------

        if value_col is not None:

            if value_col not in numeric_cols:
                return empty_chart

        else:

            value_col = numeric_cols[0]

        # -----------------------------------------------------
        # PERCENTAGE / RATE DETECTION
        # -----------------------------------------------------

        normalized_value_col = (
            str(value_col)
            .lower()
            .replace("_", " ")
            .replace("-", " ")
            .strip()
        )

        normalized_question = (
            str(question)
            .lower()
            .strip()
        )

        is_percentage = (
            "rate" in normalized_value_col
            or "percentage" in normalized_value_col
            or "percent" in normalized_value_col
            or "rate" in normalized_question
            or "percentage" in normalized_question
            or "percent" in normalized_question
        )

        # -----------------------------------------------------
        # LABELS
        # -----------------------------------------------------

        labels = []

        for item in df[label_col]:

            if pd.isna(item):

                labels.append("N/A")

            else:

                labels.append(
                    str(item)
                )

        # -----------------------------------------------------
        # VALUES
        # -----------------------------------------------------

        values = []

        for value in df[value_col]:

            try:

                if pd.isna(value):

                    values.append(0)

                elif math.isinf(float(value)):

                    values.append(0)

                else:

                    numeric_value = float(value)

                    # Do not multiply percentage values
                    # by 100 again.
                    values.append(numeric_value)

            except Exception:

                values.append(0)

        # -----------------------------------------------------
        # RETURN CHART
        # -----------------------------------------------------

        return {
            "labels": labels,

            "values": values,

            "dataset_label": str(
                value_col
            ),

            "chart_type": chart_type,

            "value_format": (
                "percentage"
                if is_percentage
                else "number"
            ),
        }
