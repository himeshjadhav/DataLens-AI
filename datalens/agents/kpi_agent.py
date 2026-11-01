import pandas as pd

from utils.logger import setup_logger
from agents.value_mapper import ValueMapper

logger = setup_logger(__name__)


class KPIAgent:

    def __init__(self):
        # Used only for KPI display labels.
        # Raw values remain unchanged for calculations.
        self.value_mapper = ValueMapper()

    def generate(
        self,
        df,
        parsed=None
    ):

        if df is None or df.empty:
            return []

        parsed = parsed or {}

        try:

            # =================================================
            # QUERY-AWARE BINARY RATE
            # =================================================
            #
            # Top/bottom rate queries intentionally return only the
            # selected group. Do not calculate "average" or
            # "contribution" from that single row.
            # =================================================

            if parsed.get("semantic_operation") == "binary_rate":

                rate_col = next(
                    (c for c in df.columns if "rate" in str(c).lower()),
                    None,
                )
                rate_label = str(parsed.get("rate_label") or "Rate").strip()
                if not rate_label.lower().endswith("rate"):
                    rate_label = f"{rate_label} Rate"

                if rate_col is not None:
                    rate_values = pd.to_numeric(
                        df[rate_col],
                        errors="coerce"
                    )

                    dimension_col = next(
                        (
                            d for d in (parsed.get("dimensions") or [])
                            if str(d).lower()
                            != str(parsed.get("rate_column", "")).lower()
                            and d in df.columns
                        ),
                        None,
                    )

                    intent_type = parsed.get("intent")
                    direction = str(
                        (parsed.get("order_by") or {}).get(
                            "direction", "DESC"
                        )
                    ).upper()

                    if (
                        intent_type in {"top_n", "bottom_n"}
                        and len(df) == 1
                    ):
                        value = rate_values.iloc[0]
                        if pd.notna(value):
                            is_top = intent_type == "top_n" or (
                                intent_type != "bottom_n" and direction == "DESC"
                            )
                            label = f"{'Highest' if is_top else 'Lowest'} {rate_label}"
                            entity_label = (
                                ("Top " if is_top else "Bottom ") + self._friendly_entity(dimension_col)
                                if dimension_col else "Selected Group"
                            )

                            entity_value = (
                                self._format_category(
                                    df.iloc[0][dimension_col],
                                    dimension_col
                                )
                                if dimension_col
                                else "N/A"
                            )

                            logger.info(
                                "KPI Agent generated query-aware binary-rate KPIs"
                            )

                            return [
                                {
                                    "label": label,
                                    "value": round(
                                        float(value),
                                        2
                                    ),
                                },
                                {
                                    "label": entity_label,
                                    "value": entity_value,
                                },
                            ]

                    valid_rates = rate_values.dropna()
                    if not valid_rates.empty:
                        highest_idx = valid_rates.idxmax()
                        lowest_idx = valid_rates.idxmin()

                        kpis = [
                            {
                                "label": f"Highest {rate_label}",
                                "value": round(
                                    float(valid_rates.max()),
                                    2
                                ),
                            },
                        ]

                        if dimension_col:
                            kpis.append({
                                "label": "Top " + str(dimension_col).replace("_", " ").title(),
                                "value": self._format_category(
                                    df.loc[highest_idx, dimension_col],
                                    dimension_col
                                ),
                            })

                        kpis.extend([
                            {
                                "label": f"Unweighted Mean Group {rate_label}",
                                "value": round(
                                    float(valid_rates.mean()),
                                    2
                                ),
                            },
                            {
                                "label": f"Lowest {rate_label}",
                                "value": round(
                                    float(valid_rates.min()),
                                    2
                                ),
                            },
                        ])

                        logger.info(
                            "KPI Agent generated binary-rate grouped KPIs"
                        )
                        return kpis

            # =================================================
            # QUERY CONTEXT
            # =================================================

            aggregation = str(
                parsed.get("aggregation", "")
            ).lower().strip()

            metric_from_query = parsed.get(
                "metric"
            )

            dimensions = parsed.get(
                "dimensions",
                []
            )

            # =================================================
            # FIND NUMERIC COLUMNS
            # =================================================

            numeric_columns = list(
                df.select_dtypes(
                    include="number"
                ).columns
            )

            if not numeric_columns:
                return []

            # =================================================
            # CHOOSE METRIC
            # =================================================

            metric_col = None

            # First preference:
            # metric generated by SQL/query
            if len(df.columns) > 0:

                # If parsed metric is directly present
                metric_col = next(
                    (col for col in numeric_columns
                     if str(col).lower() == str(metric_from_query).lower()),
                    None,
                )

            # Second preference:
            # identify aggregation result column
            if metric_col is None:

                aggregation_candidates = []

                if aggregation == "avg":
                    aggregation_candidates = [
                        "avg_" + str(metric_from_query)
                        if metric_from_query
                        else "",
                        "average_" + str(metric_from_query)
                        if metric_from_query
                        else "",
                    ]

                elif aggregation == "sum":
                    aggregation_candidates = [
                        "sum_" + str(metric_from_query)
                        if metric_from_query
                        else "",
                        "total_" + str(metric_from_query)
                        if metric_from_query
                        else "",
                    ]

                elif aggregation == "count":
                    aggregation_candidates = [
                        "total_count",
                        "count",
                        "patient_count",
                        "customer_count",
                    ]

                for candidate in aggregation_candidates:

                    for col in numeric_columns:

                        if (
                            str(col).lower()
                            == str(candidate).lower()
                        ):

                            metric_col = col
                            break

                    if metric_col is not None:
                        break

            if metric_col is None:
                metric_col = next(
                    (col for col in numeric_columns
                     if str(col).lower().startswith(("total_", "sum_", "avg_", "average_", "count_"))),
                    None,
                )

            # Third preference:
            # existing intelligent metric selection
            if metric_col is None:

                metric_col = self._choose_metric(
                    df,
                    numeric_columns
                )

            # =================================================
            # NUMERIC VALUES
            # =================================================

            values = pd.to_numeric(
                df[metric_col],
                errors="coerce"
            ).dropna()

            if values.empty:
                return []

            # =================================================
            # FRIENDLY METRIC NAME
            # =================================================

            metric_name = self._clean_metric_name(
                metric_col
            )

            # =================================================
            # SINGLE-VALUE RESULT
            # =================================================

            if len(df) == 1:

                value = values.iloc[0]

                value = self._format_number(
                    value
                )

                raw_metric = str(
                    metric_col
                ).lower()

                # -------------------------------------------------
                # COUNT
                # -------------------------------------------------

                if (
                    aggregation == "count"
                    or "count" in raw_metric
                ):

                    label = "Total Count"

                # -------------------------------------------------
                # AVG
                # -------------------------------------------------

                elif (
                    aggregation == "avg"
                    or "avg_" in raw_metric
                    or "average_" in raw_metric
                ):

                    label = (
                        f"Average {metric_name}"
                    )

                # -------------------------------------------------
                # SUM
                # -------------------------------------------------

                elif (
                    aggregation == "sum"
                    or "sum_" in raw_metric
                    or "total_" in raw_metric
                ):

                    label = (
                        f"Total {metric_name}"
                    )

                # -------------------------------------------------
                # OTHER
                # -------------------------------------------------

                else:

                    label = metric_name

                kpis = [
                    {
                        "label": label,
                        "value": value
                    }
                ]

                logger.info(
                    "KPI Agent generated single-value KPI"
                )

                return kpis

            # =================================================
            # MULTI-ROW RESULT
            # =================================================

            kpis = []

            # =================================================
            # FIND DIMENSION
            # =================================================

            dimension_col = None

            # Prefer the dimension explicitly selected
            # by Parser Agent.

            if dimensions:

                for dimension in dimensions:

                    if dimension in df.columns:

                        dimension_col = dimension
                        break

            # Fallback to intelligent entity detection

            if dimension_col is None:

                dimension_col = (
                    self._find_entity_column(
                        df,
                        metric_col
                    )
                )

            # =================================================
            # AVG + GROUP BY
            # =================================================
            #
            # Example:
            #
            # department | avg_stay
            #
            # 0          | 37.48
            # 3          | 36.08
            # 2          | 34.39
            #
            # DO NOT SUM THE AVERAGES.
            # =================================================

            if aggregation == "avg":

                # -------------------------------------------------
                # HIGHEST AVERAGE
                # -------------------------------------------------

                highest_value = float(
                    values.max()
                )

                kpis.append({
                    "label": (
                        f"Highest Average "
                        f"{metric_name}"
                    ),
                    "value": round(
                        highest_value,
                        2
                    )
                })

                # -------------------------------------------------
                # TOP DIMENSION
                # -------------------------------------------------

                if dimension_col:

                    idx = values.idxmax()

                    top_value = df.loc[
                        idx,
                        dimension_col
                    ]

                    kpis.append({
                        "label": (
                            "Top "
                            + self._friendly_entity(
                                dimension_col
                            )
                        ),
                        "value": self._format_category(
                            top_value,
                            dimension_col
                        )
                    })

                else:

                    kpis.append({
                        "label": "Top Category",
                        "value": "N/A"
                    })

                # -------------------------------------------------
                # OVERALL AVERAGE OF GROUP RESULTS
                # -------------------------------------------------

                kpis.append({
                    "label": (
                        f"Average "
                        f"{metric_name}"
                    ),
                    "value": round(
                        float(values.mean()),
                        2
                    )
                })

                # -------------------------------------------------
                # LOWEST AVERAGE
                # -------------------------------------------------

                kpis.append({
                    "label": (
                        f"Lowest Average "
                        f"{metric_name}"
                    ),
                    "value": round(
                        float(values.min()),
                        2
                    )
                })

                logger.info(
                    "KPI Agent generated AVG grouped KPIs"
                )

                return kpis

            # =================================================
            # COUNT + GROUP BY
            # =================================================

            if aggregation == "count":

                # -------------------------------------------------
                # TOTAL COUNT
                # -------------------------------------------------

                kpis.append({
                    "label": "Total Count",
                    "value": int(
                        round(
                            float(values.sum())
                        )
                    )
                })

                # -------------------------------------------------
                # HIGHEST COUNT
                # -------------------------------------------------

                kpis.append({
                    "label": (
                        f"Highest "
                        f"{metric_name}"
                    ),
                    "value": round(
                        float(values.max()),
                        2
                    )
                })

                # -------------------------------------------------
                # TOP DIMENSION
                # -------------------------------------------------

                if dimension_col:

                    idx = values.idxmax()

                    top_value = df.loc[
                        idx,
                        dimension_col
                    ]

                    kpis.append({
                        "label": (
                            "Top "
                            + self._friendly_entity(
                                dimension_col
                            )
                        ),
                        "value": self._format_category(
                            top_value,
                            dimension_col
                        )
                    })

                else:

                    kpis.append({
                        "label": "Top Category",
                        "value": "N/A"
                    })

                # -------------------------------------------------
                # AVERAGE COUNT
                # -------------------------------------------------

                kpis.append({
                    "label": (
                        f"Average "
                        f"{metric_name}"
                    ),
                    "value": round(
                        float(values.mean()),
                        2
                    )
                })

                logger.info(
                    "KPI Agent generated COUNT grouped KPIs"
                )

                return kpis

            # =================================================
            # SUM + GROUP BY
            # =================================================

            if aggregation == "sum":

                # -------------------------------------------------
                # TOTAL
                # -------------------------------------------------

                kpis.append({
                    "label": (
                        f"Total "
                        f"{metric_name}"
                    ),
                    "value": round(
                        float(values.sum()),
                        2
                    )
                })

                # -------------------------------------------------
                # HIGHEST
                # -------------------------------------------------

                kpis.append({
                    "label": (
                        f"Highest "
                        f"{metric_name}"
                    ),
                    "value": round(
                        float(values.max()),
                        2
                    )
                })

                # -------------------------------------------------
                # TOP DIMENSION
                # -------------------------------------------------

                if dimension_col:

                    idx = values.idxmax()

                    top_value = df.loc[
                        idx,
                        dimension_col
                    ]

                    kpis.append({
                        "label": (
                            "Top "
                            + self._friendly_entity(
                                dimension_col
                            )
                        ),
                        "value": self._format_category(
                            top_value,
                            dimension_col
                        )
                    })

                else:

                    kpis.append({
                        "label": "Top Category",
                        "value": "N/A"
                    })

                # -------------------------------------------------
                # AVERAGE
                # -------------------------------------------------

                kpis.append({
                    "label": (
                        f"Average "
                        f"{metric_name}"
                    ),
                    "value": round(
                        float(values.mean()),
                        2
                    )
                })

                logger.info(
                    "KPI Agent generated SUM grouped KPIs"
                )

                return kpis

            # =================================================
            # UNKNOWN AGGREGATION
            # =================================================

            # Keep backward-compatible behavior.

            kpis.append({
                "label": (
                    f"Total "
                    f"{metric_name}"
                ),
                "value": round(
                    float(values.sum()),
                    2
                )
            })

            kpis.append({
                "label": (
                    f"Highest "
                    f"{metric_name}"
                ),
                "value": round(
                    float(values.max()),
                    2
                )
            })

            if dimension_col:

                idx = values.idxmax()

                kpis.append({
                    "label": (
                        "Top "
                        + self._friendly_entity(
                            dimension_col
                        )
                    ),
                    "value": self._format_category(
                        df.loc[
                            idx,
                            dimension_col
                        ]
                    )
                })

            else:

                kpis.append({
                    "label": "Top Category",
                    "value": "N/A"
                })

            kpis.append({
                "label": (
                    f"Average "
                    f"{metric_name}"
                ),
                "value": round(
                    float(values.mean()),
                    2
                )
            })

            logger.info(
                "KPI Agent generated generic KPIs"
            )

            return kpis

        except Exception as e:

            logger.error(
                f"KPI generation failed: {e}"
            )

            return []

    # =========================================================
    # FORMAT NUMBER
    # =========================================================

    @staticmethod
    def _format_number(value):

        try:

            value = float(value)

            if value.is_integer():

                return int(value)

            return round(
                value,
                2
            )

        except Exception:

            return value

    # =========================================================
    # CLEAN METRIC NAME
    # =========================================================

    @staticmethod
    def _clean_metric_name(
        metric_col
    ):

        raw_metric = str(
            metric_col
        ).lower()

        clean_metric = (
            raw_metric
            .replace("average_", "")
            .replace("avg_", "")
            .replace("total_", "")
            .replace("sum_", "")
            .replace("count_", "")
            .replace("_", " ")
            .strip()
            .title()
        )

        return clean_metric

    # =========================================================
    # FORMAT CATEGORY
    # =========================================================

    def _format_category(
        self,
        value,
        column=None
    ):
        """
        Format a KPI category for display.

        Calculations continue to use the raw SQL value.
        ValueMapper is used only for the displayed KPI value.

        Example:
            hospital_type_code = 0
            -> Hospital Type A
        """

        if value is None:
            return "N/A"

        try:
            if pd.isna(value):
                return "N/A"
        except Exception:
            pass

        # -------------------------------------------------
        # DISPLAY-ONLY VALUE MAPPING
        # -------------------------------------------------

        if column is not None:
            try:
                mapped_value = self.value_mapper.map_value(
                    column,
                    value
                )

                if mapped_value != value:
                    return str(mapped_value)

            except Exception as e:
                logger.warning(
                    f"Could not map KPI category "
                    f"'{column}={value}': {e}"
                )

        # -------------------------------------------------
        # FALLBACK FORMATTING
        # -------------------------------------------------

        if isinstance(value, float):
            if value.is_integer():
                return int(value)

            return round(value, 2)

        if isinstance(value, int):
            return value

        return str(value)

    # =========================================================
    # CHOOSE BEST METRIC
    # =========================================================

    @staticmethod
    def _choose_metric(
        df,
        numeric_columns
    ):

        preferred = [

            # Business
            "total_profit",
            "profit",

            "total_sales",
            "sales",

            "revenue",
            "total_revenue",

            "total_amount",
            "amount",

            # Healthcare
            "average_stay",
            "avg_stay",
            "total_stay",
            "stay",

            "admission_deposit",

            # Generic
            "total_count",
            "count",

        ]

        for preferred_name in preferred:

            for col in numeric_columns:

                if (
                    str(col).lower()
                    == preferred_name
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
        ]
        return metric_candidates[0] if metric_candidates else numeric_columns[0]

    # =========================================================
    # FIND ENTITY / DIMENSION
    # =========================================================

    @staticmethod
    def _find_entity_column(
        df,
        metric_col
    ):

        # -------------------------------------------------
        # IMPORTANT:
        # Numeric dimensions are valid.
        #
        # Healthcare datasets commonly encode categories
        # as 0,1,2,3...
        # -------------------------------------------------

        preferred_entities = [

            "customer_name",
            "customer_id",

            "product_name",
            "product_id",

            "patientid",
            "patient_id",

            "hospital_code",

            "department",

            "diagnosis",

            "region",

            "category",

            "sub_category",

            "state",

            "city",

        ]

        # First check preferred names
        # regardless of their dtype.

        for preferred in preferred_entities:

            for col in df.columns:

                if (
                    str(col).lower()
                    == preferred
                    and col != metric_col
                ):

                    return col

        # Avoid selecting temporal fields as entity labels. Prefer an
        # unrecognized categorical field; explicit parsed dimensions are
        # resolved by generate() before reaching this fallback.

        for col in df.columns:

            if col == metric_col:
                continue

            name = str(col).strip().lower()
            if any(token in name for token in ("date", "time", "timestamp", "period")):
                continue

            if not pd.api.types.is_numeric_dtype(df[col]):
                return col

        return None

    # =========================================================
    # FRIENDLY ENTITY NAME
    # =========================================================

    @staticmethod
    def _friendly_entity(
        column
    ):

        mapping = {

            "patientid":
                "Patient",

            "patient_id":
                "Patient",

            "customer_name":
                "Customer",

            "customer_id":
                "Customer",

            "product_name":
                "Product",

            "product_id":
                "Product",

            "department":
                "Department",

            "diagnosis":
                "Diagnosis",

            "region":
                "Region",

            "hospital_code":
                "Hospital",

            "hospital_name":
                "Hospital",

            "hospital_type_code":
                "Hospital Type",

            "category":
                "Category",

            "sub_category":
                "Category",

            "state":
                "State",

            "city":
                "City",

        }

        key = str(
            column
        ).lower()

        return mapping.get(
            key,
            str(column)
            .replace("_", " ")
            .title()
        )
