import pandas as pd

from utils.logger import setup_logger

logger = setup_logger(__name__)


class KPIAgent:

    def generate(
        self,
        df
    ):

        if df is None or df.empty:
            return []

        try:

            # -------------------------------------------------
            # FIND NUMERIC COLUMNS
            # -------------------------------------------------

            numeric_columns = list(
                df.select_dtypes(
                    include="number"
                ).columns
            )

            if not numeric_columns:
                return []

            # -------------------------------------------------
            # CHOOSE BEST METRIC
            # -------------------------------------------------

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

            # -------------------------------------------------
            # METRIC NAME
            # -------------------------------------------------

            metric_name = (
                str(metric_col)
                .replace("total_", "")
                .replace("_", " ")
                .title()
            )

            # =================================================
            # SINGLE-VALUE / AGGREGATE RESULT
            # =================================================

            if len(df) == 1:

                value = values.iloc[0]

                if float(value).is_integer():

                    value = int(value)

                else:

                    value = round(
                        float(value),
                        2
                    )

                raw_metric = str(
                    metric_col
                ).lower()

                # -------------------------------------------------
                # REMOVE AGGREGATION PREFIXES
                # -------------------------------------------------

                clean_metric = (
                    raw_metric
                    .replace("average_", "")
                    .replace("avg_", "")
                    .replace("total_", "")
                    .replace("sum_", "")
                    .replace("count_", "")
                    .replace("_", " ")
                    .title()
                )

                # -------------------------------------------------
                # FRIENDLY SINGLE-VALUE LABEL
                # -------------------------------------------------

                if (
                    "count" in raw_metric
                    or raw_metric == "total_count"
                ):

                    label = "Total Count"

                elif (
                    "average_" in raw_metric
                    or "avg_" in raw_metric
                ):

                    label = (
                        f"Average {clean_metric}"
                    )

                elif (
                    "sum_" in raw_metric
                    or "total_" in raw_metric
                ):

                    label = (
                        f"Total {clean_metric}"
                    )

                else:

                    label = clean_metric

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
            # NORMAL MULTI-ROW RESULT
            # =================================================

            kpis = []

            # -------------------------------------------------
            # TOTAL
            # -------------------------------------------------

            kpis.append({
                "label": (
                    f"Total {metric_name}"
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
                    f"Highest {metric_name}"
                ),
                "value": round(
                    float(values.max()),
                    2
                )
            })

            # -------------------------------------------------
            # TOP ENTITY
            # -------------------------------------------------

            entity_col = (
                self._find_entity_column(
                    df,
                    metric_col
                )
            )

            if entity_col:

                idx = values.idxmax()

                kpis.append({
                    "label": (
                        "Top "
                        + self._friendly_entity(
                            entity_col
                        )
                    ),
                    "value": str(
                        df.loc[
                            idx,
                            entity_col
                        ]
                    )
                })

            else:

                # Keep KPI count consistent
                kpis.append({
                    "label": "Top Category",
                    "value": "N/A"
                })

            # -------------------------------------------------
            # AVERAGE
            # -------------------------------------------------

            kpis.append({
                "label": (
                    f"Average {metric_name}"
                ),
                "value": round(
                    float(values.mean()),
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

        # -------------------------------------------------
        # Exact preferred match
        # -------------------------------------------------

        for preferred_name in preferred:

            for col in numeric_columns:

                if (
                    str(col).lower()
                    == preferred_name
                ):

                    return col

        # -------------------------------------------------
        # Fallback
        # -------------------------------------------------

        return numeric_columns[-1]

    # =========================================================
    # FIND ENTITY COLUMN
    # =========================================================

    @staticmethod
    def _find_entity_column(
        df,
        metric_col
    ):

        # -------------------------------------------------
        # Prefer meaningful entity/category columns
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

        for preferred in preferred_entities:

            for col in df.columns:

                if (
                    str(col).lower()
                    == preferred
                    and col != metric_col
                ):

                    return col

        # -------------------------------------------------
        # Generic non-numeric fallback
        # -------------------------------------------------

        for col in df.columns:

            if col == metric_col:
                continue

            if not pd.api.types.is_numeric_dtype(
                df[col]
            ):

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