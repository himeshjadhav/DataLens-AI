import pandas as pd
import numpy as np

from utils.logger import setup_logger


logger = setup_logger(__name__)


class RootCauseAgent:

    def generate(
        self,
        df,
        source_df=None
    ):
        """
        Root Cause Analysis Agent.

        df:
            SQL/query result.

        source_df:
            Original dataset. This is important because an aggregate
            SQL result may contain only one row and cannot explain
            the underlying cause by itself.
        """

        if df is None or df.empty:
            return []

        # If original dataset is not supplied, fall back to query result.
        analysis_df = (
            source_df
            if source_df is not None and not source_df.empty
            else df
        )

        try:

            causes = []

            # =====================================================
            # DETECT IMPORTANT COLUMNS
            # =====================================================

            profit_col = self._find_column(
                analysis_df,
                [
                    "profit",
                    "total_profit",
                    "net_profit",
                    "profit_amount"
                ]
            )

            sales_col = self._find_column(
                analysis_df,
                [
                    "sales",
                    "revenue",
                    "total_sales",
                    "amount"
                ]
            )

            discount_col = self._find_column(
                analysis_df,
                [
                    "discount",
                    "discount_rate",
                    "discount_percent"
                ]
            )

            quantity_col = self._find_column(
                analysis_df,
                [
                    "quantity",
                    "units",
                    "qty"
                ]
            )

            category_col = self._find_column(
                analysis_df,
                [
                    "category",
                    "sub_category",
                    "subcategory"
                ]
            )

            region_col = self._find_column(
                analysis_df,
                [
                    "region",
                    "area",
                    "zone"
                ]
            )

            product_col = self._find_column(
                analysis_df,
                [
                    "product_name",
                    "product",
                    "item"
                ]
            )

            customer_col = self._find_column(
                analysis_df,
                [
                    "customer_name",
                    "customer",
                    "client"
                ]
            )

            # =====================================================
            # PROFITABILITY ANALYSIS
            # =====================================================

            if profit_col:

                profit = pd.to_numeric(
                    analysis_df[profit_col],
                    errors="coerce"
                ).dropna()

                if not profit.empty:

                    total_profit = float(
                        profit.sum()
                    )

                    # -------------------------------------------------
                    # NEGATIVE PROFIT
                    # -------------------------------------------------

                    loss_rows = (
                        analysis_df[
                            pd.to_numeric(
                                analysis_df[profit_col],
                                errors="coerce"
                            ) < 0
                        ]
                    )

                    if len(loss_rows) > 0:

                        loss_profit = pd.to_numeric(
                            loss_rows[profit_col],
                            errors="coerce"
                        ).sum()

                        loss_percentage = (
                            len(loss_rows)
                            / len(analysis_df)
                            * 100
                        )

                        causes.append(
                            f"{len(loss_rows):,} records "
                            f"({loss_percentage:.1f}% of the dataset) "
                            f"have negative profit, indicating "
                            f"loss-making transactions."
                        )

                        causes.append(
                            f"Loss-making records contribute "
                            f"{abs(float(loss_profit)):,.2f} "
                            f"in negative profit."
                        )

                    # -------------------------------------------------
                    # PROFIT CONCENTRATION
                    # -------------------------------------------------

                    if len(profit) >= 3:

                        sorted_profit = (
                            profit
                            .sort_values(
                                ascending=False
                            )
                        )

                        top3_profit = float(
                            sorted_profit.head(3).sum()
                        )

                        if total_profit != 0:

                            contribution = (
                                top3_profit
                                / total_profit
                                * 100
                            )

                            if contribution > 40:

                                causes.append(
                                    f"The top 3 profit "
                                    f"contributors account for "
                                    f"{contribution:.1f}% of total "
                                    f"profit, indicating high "
                                    f"profit concentration."
                                )

                    # -------------------------------------------------
                    # PROFIT VARIABILITY
                    # -------------------------------------------------

                    if len(profit) > 1:

                        mean_profit = float(
                            profit.mean()
                        )

                        std_profit = float(
                            profit.std()
                        )

                        if mean_profit != 0:

                            cv = abs(
                                std_profit
                                / mean_profit
                            )

                            if cv > 1:

                                causes.append(
                                    "Profit varies substantially "
                                    "across transactions, suggesting "
                                    "uneven financial performance."
                                )

            # =====================================================
            # DISCOUNT VS PROFIT ANALYSIS
            # =====================================================

            if profit_col and discount_col:

                temp = analysis_df[
                    [profit_col, discount_col]
                ].copy()

                temp[profit_col] = pd.to_numeric(
                    temp[profit_col],
                    errors="coerce"
                )

                temp[discount_col] = pd.to_numeric(
                    temp[discount_col],
                    errors="coerce"
                )

                temp = temp.dropna()

                if len(temp) > 2:

                    correlation = temp[
                        profit_col
                    ].corr(
                        temp[discount_col]
                    )

                    if pd.notna(correlation):

                        if correlation < -0.30:

                            causes.append(
                                f"Discount and profit show a "
                                f"negative relationship "
                                f"(correlation: "
                                f"{correlation:.2f}), suggesting "
                                f"that higher discounts may be "
                                f"associated with lower profit."
                            )

                        elif correlation > 0.30:

                            causes.append(
                                f"Discount and profit show a "
                                f"positive relationship "
                                f"(correlation: "
                                f"{correlation:.2f}) in the "
                                f"available data."
                            )

            # =====================================================
            # CATEGORY / SUB-CATEGORY ANALYSIS
            # =====================================================

            if profit_col and category_col:

                category_data = (
                    analysis_df[
                        [category_col, profit_col]
                    ]
                    .copy()
                )

                category_data[profit_col] = pd.to_numeric(
                    category_data[profit_col],
                    errors="coerce"
                )

                category_data = category_data.dropna(
                    subset=[profit_col]
                )

                if not category_data.empty:

                    grouped = (
                        category_data
                        .groupby(
                            category_col
                        )[profit_col]
                        .sum()
                        .sort_values()
                    )

                    if len(grouped) > 0:

                        worst_category = str(
                            grouped.index[0]
                        )

                        worst_value = float(
                            grouped.iloc[0]
                        )

                        if worst_value < 0:

                            causes.append(
                                f"{worst_category} is the "
                                f"lowest-performing category "
                                f"with total profit of "
                                f"{worst_value:,.2f}."
                            )

                        if len(grouped) >= 2:

                            best_category = str(
                                grouped.index[-1]
                            )

                            best_value = float(
                                grouped.iloc[-1]
                            )

                            causes.append(
                                f"{best_category} is the "
                                f"highest-profit category "
                                f"with total profit of "
                                f"{best_value:,.2f}."
                            )

            # =====================================================
            # REGION ANALYSIS
            # =====================================================

            if profit_col and region_col:

                region_data = (
                    analysis_df[
                        [region_col, profit_col]
                    ]
                    .copy()
                )

                region_data[profit_col] = pd.to_numeric(
                    region_data[profit_col],
                    errors="coerce"
                )

                region_data = region_data.dropna(
                    subset=[profit_col]
                )

                grouped = (
                    region_data
                    .groupby(
                        region_col
                    )[profit_col]
                    .sum()
                    .sort_values()
                )

                if len(grouped) > 0:

                    worst_region = str(
                        grouped.index[0]
                    )

                    worst_region_profit = float(
                        grouped.iloc[0]
                    )

                    if worst_region_profit < 0:

                        causes.append(
                            f"{worst_region} is generating "
                            f"negative total profit of "
                            f"{worst_region_profit:,.2f}."
                        )

            # =====================================================
            # PRODUCT ANALYSIS
            # =====================================================

            if profit_col and product_col:

                product_data = (
                    analysis_df[
                        [product_col, profit_col]
                    ]
                    .copy()
                )

                product_data[profit_col] = pd.to_numeric(
                    product_data[profit_col],
                    errors="coerce"
                )

                product_data = product_data.dropna(
                    subset=[profit_col]
                )

                grouped = (
                    product_data
                    .groupby(
                        product_col
                    )[profit_col]
                    .sum()
                    .sort_values()
                )

                if len(grouped) > 0:

                    worst_product = str(
                        grouped.index[0]
                    )

                    worst_product_profit = float(
                        grouped.iloc[0]
                    )

                    if worst_product_profit < 0:

                        causes.append(
                            f"{worst_product} is a "
                            f"loss-making product with "
                            f"total profit of "
                            f"{worst_product_profit:,.2f}."
                        )

            # =====================================================
            # QUANTITY / PROFIT ANALYSIS
            # =====================================================

            if (
                profit_col
                and quantity_col
            ):

                quantity = pd.to_numeric(
                    analysis_df[quantity_col],
                    errors="coerce"
                )

                profit = pd.to_numeric(
                    analysis_df[profit_col],
                    errors="coerce"
                )

                temp = pd.DataFrame({
                    "quantity": quantity,
                    "profit": profit
                }).dropna()

                if len(temp) > 2:

                    correlation = temp[
                        "quantity"
                    ].corr(
                        temp["profit"]
                    )

                    if pd.notna(correlation):

                        if correlation < -0.30:

                            causes.append(
                                f"Quantity and profit show a "
                                f"negative relationship "
                                f"(correlation: "
                                f"{correlation:.2f}), suggesting "
                                f"that higher-volume transactions "
                                f"do not necessarily produce "
                                f"higher profitability."
                            )

            # =====================================================
            # FALLBACK
            # =====================================================

            if not causes:

                numeric_columns = list(
                    analysis_df.select_dtypes(
                        include="number"
                    ).columns
                )

                if numeric_columns:

                    metric_col = self._choose_metric(
                        analysis_df,
                        numeric_columns
                    )

                    values = pd.to_numeric(
                        analysis_df[metric_col],
                        errors="coerce"
                    ).dropna()

                    if len(values) > 1:

                        causes.append(
                            f"The analysis shows variation "
                            f"in {str(metric_col).replace('_', ' ')} "
                            f"across the available records."
                        )

                    else:

                        causes.append(
                            "Insufficient variation in the "
                            "available data for detailed "
                            "root-cause analysis."
                        )

                else:

                    causes.append(
                        "No suitable numeric metrics were "
                        "available for root-cause analysis."
                    )

            logger.info(
                "Root Cause Agent generated "
                f"{len(causes)} findings"
            )

            return causes

        except Exception as e:

            logger.error(
                f"Root Cause Agent failed: {e}"
            )

            return []

    # =========================================================
    # COLUMN DETECTION
    # =========================================================

    @staticmethod
    def _find_column(
        df,
        candidates
    ):

        normalized = {
            str(col).lower().strip(): col
            for col in df.columns
        }

        for candidate in candidates:

            candidate_lower = (
                candidate.lower().strip()
            )

            if candidate_lower in normalized:

                return normalized[
                    candidate_lower
                ]

        # Partial matching

        for col in df.columns:

            col_lower = str(col).lower()

            for candidate in candidates:

                if candidate.lower() in col_lower:

                    return col

        return None

    # =========================================================
    # METRIC SELECTION
    # =========================================================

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

                if (
                    str(col).lower()
                    == preferred_name
                ):

                    return col

        return numeric_columns[-1]
