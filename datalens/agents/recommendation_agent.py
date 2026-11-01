import pandas as pd

from utils.logger import setup_logger


logger = setup_logger(__name__)


class RecommendationAgent:
    """
    Converts measured findings into practical actions.

    Returns a list of strings to remain compatible with the existing
    AnalyticsPipeline and Dashboard response contract.
    """

    def generate(
        self,
        df,
        question: str,
        insights,
        root_cause,
        anomalies,
        source_df=None,
    ):
        analysis_df = (
            source_df
            if isinstance(source_df, pd.DataFrame) and not source_df.empty
            else df
        )

        if not isinstance(analysis_df, pd.DataFrame) or analysis_df.empty:
            return []

        try:
            recommendations = []
            metric_col = self._choose_metric(analysis_df)
            metric_name = str(metric_col).lower() if metric_col is not None else ""

            causes = self._as_text_list(root_cause)
            insight_items = self._as_text_list(insights)
            anomaly_items = self._as_text_list(anomalies)
            cause_text = " ".join(causes).lower()
            insight_text = " ".join(insight_items).lower()
            question_text = str(question or "").lower()
            evidence_text = f"{cause_text} {insight_text}"

            profit_col = self._find_column(
                analysis_df, ["profit", "total_profit", "net_profit", "profit_amount"]
            )
            discount_col = self._find_column(
                analysis_df, ["discount", "discount_rate", "discount_percent"]
            )

            # Avoid recalculating loss totals from a limited SQL result when
            # RootCauseAgent already supplied full-dataset loss evidence.
            has_loss_finding = any(
                term in evidence_text
                for term in ("negative profit", "loss-making", "loss making")
            )
            profit_signal = any(
                term in f"{question_text} {evidence_text}"
                for term in ("profit", "loss", "margin")
            )
            if (
                profit_col
                and profit_signal
                and not has_loss_finding
                and pd.api.types.is_numeric_dtype(analysis_df[profit_col])
            ):
                profit = pd.to_numeric(
                    analysis_df[profit_col], errors="coerce"
                ).dropna()
                if not profit.empty and (profit < 0).any():
                    loss_count = int((profit < 0).sum())
                    loss_total = abs(float(profit[profit < 0].sum()))
                    recommendations.append(
                        f"The analyzed data contains {loss_count:,} rows where "
                        f"{profit_col} is negative (combined value -{loss_total:,.2f}). "
                        "Review the underlying records and relevant cost or measurement rules "
                        "before making operational changes."
                    )

            discount_signal = "discount" in evidence_text or "discount" in question_text
            if (
                discount_col
                and profit_col
                and discount_signal
                and pd.api.types.is_numeric_dtype(analysis_df[discount_col])
                and pd.api.types.is_numeric_dtype(analysis_df[profit_col])
            ):
                recommendations.append(
                    f"Compare {discount_col} with {profit_col} across the analyzed records. "
                    "Check for confounding factors before changing thresholds or policies, "
                    "and validate any change with a controlled comparison."
                )

            segment_signal = any(
                term in evidence_text
                for term in ("lowest", "highest", "weakest", "strongest", "variation", "outlier")
            )
            has_segment = any(
                not pd.api.types.is_numeric_dtype(analysis_df[col])
                and str(col).lower() not in {str(profit_col).lower(), str(discount_col).lower()}
                for col in analysis_df.columns
            )
            if segment_signal and has_segment:
                recommendations.append(
                    "Compare the segments highlighted by the findings, verify their "
                    "sample sizes and underlying records, then investigate plausible "
                    "drivers before changing operations."
                )

            if anomaly_items:
                recommendations.append(
                    f"Review the {len(anomaly_items)} detected anomalous "
                    f"observation(s), verify the underlying records, and determine "
                    "whether each reflects a data-quality issue or a genuine event."
                )

            if not recommendations:
                if metric_name and has_segment:
                    recommendations.append(
                        f"Compare {metric_name.replace('_', ' ')} across the available "
                        "segments, check group sizes, and validate notable differences "
                        "against the underlying records."
                    )
                elif metric_name:
                    recommendations.append(
                        f"Validate the analyzed {metric_name.replace('_', ' ')} values "
                        "against source records and an appropriate baseline before acting."
                    )
                else:
                    recommendations.append(
                        "Collect a clearly defined measure and relevant context before "
                        "making operational recommendations."
                    )

            recommendations = list(dict.fromkeys(recommendations))
            logger.info(
                "Recommendation Agent generated %s recommendations",
                len(recommendations),
            )
            return recommendations[:8]

        except Exception as exc:
            logger.exception("Recommendation Agent failed: %s", exc)
            return [
                "Recommendations could not be generated from the available data."
            ]

    @staticmethod
    def _as_text_list(items):
        if items is None:
            return []
        if isinstance(items, str):
            return [items] if items.strip() else []
        if isinstance(items, dict):
            return [
                str(value)
                for value in items.values()
                if value is not None and str(value).strip()
            ]
        if isinstance(items, (list, tuple, set)):
            output = []
            for item in items:
                if isinstance(item, dict):
                    text = (
                        item.get("message")
                        or item.get("description")
                        or item.get("explanation")
                        or item.get("title")
                    )
                    if text:
                        output.append(str(text))
                elif item is not None and str(item).strip():
                    output.append(str(item))
            return output
        return [str(items)]

    @staticmethod
    def _find_column(df, candidates):
        normalize = lambda value: "".join(
            ch for ch in str(value).lower() if ch.isalnum()
        )
        lookup = {normalize(col): col for col in df.columns}
        for candidate in candidates:
            key = normalize(candidate)
            if key in lookup:
                return lookup[key]
        return None

    @classmethod
    def _choose_metric(cls, df):
        numeric_columns = list(df.select_dtypes(include="number").columns)
        if not numeric_columns:
            return None

        # Query outputs commonly expose the measure through an aggregate alias.
        for col in numeric_columns:
            if str(col).strip().lower().startswith(
                ("total_", "sum_", "avg_", "average_", "count_")
            ):
                return col

        preferred = [
            "profit", "total_profit", "net_profit",
            "sales", "revenue", "total_sales",
            "amount", "billing_amount", "total_count", "count",
        ]
        lookup = {str(col).lower(): col for col in numeric_columns}
        for name in preferred:
            if name in lookup:
                return lookup[name]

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
