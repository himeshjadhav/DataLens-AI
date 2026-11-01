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
            anomaly_items = self._as_text_list(anomalies)
            cause_text = " ".join(causes).lower()
            question_text = str(question or "").lower()
            combined = f"{question_text} {cause_text}"

            profit_col = self._find_column(
                analysis_df, ["profit", "total_profit", "net_profit", "profit_amount"]
            )
            discount_col = self._find_column(
                analysis_df, ["discount", "discount_rate", "discount_percent"]
            )

            # Avoid recalculating loss totals from a limited SQL result when
            # RootCauseAgent already supplied full-dataset loss evidence.
            has_loss_finding = any(
                "negative profit" in cause.lower()
                or "loss-making" in cause.lower()
                for cause in causes
            )
            if profit_col and not has_loss_finding:
                profit = pd.to_numeric(
                    analysis_df[profit_col], errors="coerce"
                ).dropna()
                if not profit.empty and (profit < 0).any():
                    loss_count = int((profit < 0).sum())
                    loss_total = abs(float(profit[profit < 0].sum()))
                    recommendations.append(
                        f"The current result contains {loss_count:,} loss-making "
                        f"row(s) with combined negative profit of -{loss_total:,.2f}. "
                        f"Review their selling prices, direct costs, discount levels, "
                        f"and fulfillment costs before changing product or customer strategy."
                    )

            discount_signal = any(
                term in combined
                for term in ["discount", "discount band", "discount and profit"]
            )
            if discount_col and discount_signal:
                recommendations.append(
                    "Introduce discount guardrails: define approval thresholds, "
                    "set minimum margin checks, and review high-discount transactions "
                    "against their realized profit. Validate the policy with a "
                    "controlled before/after comparison."
                )

            if any(
                term in combined
                for term in ["sub-category", "subcategory", "category"]
            ):
                recommendations.append(
                    "Review the identified low-profit categories and sub-categories "
                    "individually. Check product mix, pricing, supplier cost, returns, "
                    "and discount practices before discontinuing or repricing items."
                )

            if "region" in combined:
                recommendations.append(
                    "Investigate the lowest-margin region by comparing its product mix, "
                    "discount rate, shipping/fulfillment costs, and customer mix with "
                    "higher-margin regions."
                )

            if any(term in combined for term in ["product", "loss-making product"]):
                recommendations.append(
                    "Create a product-level profitability review for loss-making items. "
                    "Consider repricing, supplier negotiation, assortment changes, or "
                    "targeted promotion limits only after validating unit economics."
                )

            if any(term in combined for term in ["customer", "client"]):
                recommendations.append(
                    "Review customer-level contribution using both revenue and profit; "
                    "avoid prioritizing high-revenue accounts that consistently produce "
                    "negative or very low margins."
                )

            if anomaly_items:
                recommendations.append(
                    f"Investigate the {len(anomaly_items)} detected anomalous "
                    f"observation(s), verify the underlying records, and determine "
                    f"whether each reflects a data-quality issue or a genuine business event."
                )

            if not recommendations:
                if "profit" in metric_name:
                    recommendations.append(
                        "Track profit and profit margin together, then investigate "
                        "the segments with the weakest contribution."
                    )
                elif any(
                    word in metric_name
                    for word in ["sales", "revenue", "amount", "billing", "cost"]
                ):
                    recommendations.append(
                        "Compare the strongest and weakest segments using both volume "
                        "and profitability before allocating additional resources."
                    )
                elif metric_name:
                    recommendations.append(
                        f"Monitor {metric_name.replace('_', ' ')} over time and compare "
                        f"its distribution across relevant business segments."
                    )
                else:
                    recommendations.append(
                        "Collect additional numeric and segment-level evidence before "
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

        preferred = [
            "profit", "total_profit", "net_profit",
            "sales", "revenue", "total_sales",
            "amount", "billing_amount", "total_count", "count",
        ]
        lookup = {str(col).lower(): col for col in numeric_columns}
        for name in preferred:
            if name in lookup:
                return lookup[name]
        return numeric_columns[0]
