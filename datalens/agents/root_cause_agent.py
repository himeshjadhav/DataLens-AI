import pandas as pd
import numpy as np

from utils.logger import setup_logger


logger = setup_logger(__name__)


class RootCauseAgent:
    """
    Evidence-based root-cause analysis.

    The SQL result is retained as a fallback, while source_df is preferred
    because aggregate query results may hide transaction-level patterns.
    The agent returns a list of strings to preserve the existing API contract.
    """

    def generate(self, df, source_df=None):
        analysis_df = (
            source_df
            if isinstance(source_df, pd.DataFrame) and not source_df.empty
            else df
        )

        if not isinstance(analysis_df, pd.DataFrame) or analysis_df.empty:
            return []

        try:
            work = analysis_df.copy()
            causes = []

            profit_col = self._find_column(
                work, ["profit", "total_profit", "net_profit", "profit_amount"]
            )
            sales_col = self._find_column(
                work, ["sales", "revenue", "total_sales", "sales_amount", "amount"]
            )
            discount_col = self._find_column(
                work, ["discount", "discount_rate", "discount_percent"]
            )
            quantity_col = self._find_column(work, ["quantity", "units", "qty"])

            dimensions = {
                "sub-category": self._find_column(
                    work, ["sub_category", "subcategory", "sub-category"]
                ),
                "category": self._find_column(work, ["category", "product_category"]),
                "region": self._find_column(work, ["region", "area", "zone"]),
                "product": self._find_column(work, ["product_name", "product", "item"]),
                "customer": self._find_column(
                    work, ["customer_name", "customer", "client"]
                ),
            }

            if not profit_col:
                return self._fallback(work)

            work[profit_col] = pd.to_numeric(work[profit_col], errors="coerce")
            if sales_col:
                work[sales_col] = pd.to_numeric(work[sales_col], errors="coerce")
            if discount_col:
                work[discount_col] = pd.to_numeric(
                    work[discount_col], errors="coerce"
                )
            if quantity_col:
                work[quantity_col] = pd.to_numeric(
                    work[quantity_col], errors="coerce"
                )

            valid_profit = work.dropna(subset=[profit_col])
            if valid_profit.empty:
                return self._fallback(work)

            total_profit = float(valid_profit[profit_col].sum())
            negative_rows = valid_profit[valid_profit[profit_col] < 0]

            # 1. Transaction-level loss exposure.
            if not negative_rows.empty:
                loss_amount = abs(float(negative_rows[profit_col].sum()))
                loss_pct = len(negative_rows) / len(valid_profit) * 100
                causes.append(
                    f"{len(negative_rows):,} of {len(valid_profit):,} records "
                    f"({loss_pct:.1f}%) have negative profit; their combined "
                    f"negative-profit contribution is -{loss_amount:,.2f}."
                )

            # 2. Overall margin, when revenue/sales is available.
            if sales_col:
                total_sales = float(valid_profit[sales_col].fillna(0).sum())
                if total_sales > 0:
                    margin = total_profit / total_sales * 100
                    causes.append(
                        f"Overall profit margin is {margin:.2f}% "
                        f"(profit {total_profit:,.2f} on sales {total_sales:,.2f})."
                    )

            # 3. Discount relationship and discount-band comparison.
            if discount_col:
                discount_data = valid_profit[[profit_col, discount_col]].dropna()
                if len(discount_data) >= 3:
                    corr = discount_data[discount_col].corr(
                        discount_data[profit_col]
                    )
                    if pd.notna(corr) and abs(float(corr)) >= 0.30:
                        direction = "negative" if corr < 0 else "positive"
                        causes.append(
                            f"Discount and profit have a {direction} association "
                            f"(Pearson correlation {corr:.2f}); this is an association, "
                            f"not proof that discounts caused the profit change."
                        )

                d = discount_data[discount_col].astype(float)
                if not d.empty:
                    if d.max() > 1:
                        d = d / 100.0
                    banded = discount_data.copy()
                    banded["__discount_rate"] = d
                    banded["__discount_band"] = pd.cut(
                        banded["__discount_rate"],
                        bins=[
                            -0.000001, 0.10, 0.20, 0.30, 0.40, 0.50, 1.000001
                        ],
                        labels=[
                            "0–10%", "10–20%", "20–30%",
                            "30–40%", "40–50%", "50%+"
                        ],
                        include_lowest=True,
                    )
                    grouped = banded.groupby(
                        "__discount_band", observed=False
                    ).agg(
                        records=(profit_col, "size"),
                        profit=(profit_col, "sum"),
                    )
                    loss_bands = grouped[
                        (grouped["records"] > 0) & (grouped["profit"] < 0)
                    ]
                    if not loss_bands.empty:
                        worst_band = loss_bands["profit"].idxmin()
                        row = loss_bands.loc[worst_band]
                        causes.append(
                            f"The {worst_band} discount band has negative combined "
                            f"profit of {float(row['profit']):,.2f} across "
                            f"{int(row['records']):,} records."
                        )

            # 4. Segment-level profitability. Prefer sub-category to category.
            segment_col = dimensions["sub-category"] or dimensions["category"]
            segment_label = (
                "sub-category" if dimensions["sub-category"] else "category"
            )
            if segment_col:
                grouped = self._group_profit(
                    valid_profit, segment_col, profit_col, sales_col
                )
                if not grouped.empty:
                    loss_segments = grouped[
                        grouped["profit"] < 0
                    ].sort_values("profit")
                    for name, row in loss_segments.head(3).iterrows():
                        margin_text = (
                            f", profit margin {row['margin']:.2f}%"
                            if pd.notna(row.get("margin", np.nan))
                            else ""
                        )
                        causes.append(
                            f"{segment_label.title()} '{name}' generated "
                            f"{row['profit']:,.2f} profit{margin_text}."
                        )

                    if loss_segments.empty and len(grouped) > 1:
                        worst_name = str(grouped["profit"].idxmin())
                        worst_value = float(grouped["profit"].min())
                        causes.append(
                            f"'{worst_name}' is the weakest-performing {segment_label} "
                            f"by total profit ({worst_value:,.2f}), although it remains profitable."
                        )

            # 5. Regional comparison by profit margin, not raw profit alone.
            region_col = dimensions["region"]
            if region_col:
                regional = self._group_profit(
                    valid_profit, region_col, profit_col, sales_col
                )
                if len(regional) > 1:
                    if sales_col:
                        eligible = regional[regional["sales"] > 0]
                        if not eligible.empty:
                            worst = eligible["margin"].idxmin()
                            row = eligible.loc[worst]
                            causes.append(
                                f"Region '{worst}' has the lowest regional profit "
                                f"margin ({row['margin']:.2f}%), with profit "
                                f"{row['profit']:,.2f} on sales {row['sales']:,.2f}."
                            )
                    else:
                        worst = regional["profit"].idxmin()
                        causes.append(
                            f"Region '{worst}' has the lowest total profit "
                            f"({regional.loc[worst, 'profit']:,.2f})."
                        )

            # 6. Product-level losses, if product names are available.
            product_col = dimensions["product"]
            if product_col and product_col != segment_col:
                products = self._group_profit(
                    valid_profit, product_col, profit_col, sales_col
                )
                loss_products = products[
                    products["profit"] < 0
                ].sort_values("profit")
                for name, row in loss_products.head(3).iterrows():
                    causes.append(
                        f"Product '{name}' generated negative total profit "
                        f"of {row['profit']:,.2f}."
                    )

            # 7. Quantity/profit relationship is supporting evidence only.
            if quantity_col:
                qty_data = valid_profit[[quantity_col, profit_col]].dropna()
                if len(qty_data) >= 3:
                    corr = qty_data[quantity_col].corr(qty_data[profit_col])
                    if pd.notna(corr) and corr < -0.30:
                        causes.append(
                            f"Quantity and profit have a negative association "
                            f"(correlation {corr:.2f}); higher-volume records do not "
                            f"consistently correspond to higher profit."
                        )

            causes = list(dict.fromkeys(causes))
            if not causes:
                causes = self._fallback(work)

            logger.info("Root Cause Agent generated %s findings", len(causes))
            return causes[:10]

        except Exception as exc:
            logger.exception("Root Cause Agent failed: %s", exc)
            return []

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

    @staticmethod
    def _group_profit(df, dimension, profit_col, sales_col=None):
        cols = [dimension, profit_col]
        if sales_col:
            cols.append(sales_col)
        temp = df[cols].copy().dropna(subset=[dimension, profit_col])
        aggregations = {
            "profit": (profit_col, "sum"),
            "records": (profit_col, "size"),
        }
        if sales_col:
            aggregations["sales"] = (sales_col, "sum")
        grouped = temp.groupby(dimension, dropna=True).agg(**aggregations)
        if sales_col:
            grouped["margin"] = np.where(
                grouped["sales"] > 0,
                grouped["profit"] / grouped["sales"] * 100,
                np.nan,
            )
        return grouped.sort_values("profit")

    @staticmethod
    def _fallback(df):
        numeric = list(df.select_dtypes(include="number").columns)
        if numeric:
            return [
                "Profit-specific root causes could not be assessed because no "
                "recognized profit column was found. Available numeric fields "
                f"include: {', '.join(map(str, numeric[:5]))}."
            ]
        return ["Insufficient numeric data is available for root-cause analysis."]
