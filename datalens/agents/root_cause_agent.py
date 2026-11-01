import pandas as pd
import numpy as np

from utils.logger import setup_logger


logger = setup_logger(__name__)


class RootCauseAgent:
    """
    Evidence-based root-cause analysis.

    The query result is preferred so findings respect the query's filters.
    source_df is only used when there is no usable query result.
    The agent returns a list of strings to preserve the existing API contract.
    """

    def generate(self, df, source_df=None):
        analysis_df = (
            df if isinstance(df, pd.DataFrame) and not df.empty else source_df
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
                margin_data = valid_profit[[profit_col, sales_col]].dropna()
                total_profit_for_margin = float(margin_data[profit_col].sum())
                total_sales = float(margin_data[sales_col].sum())
                if total_sales > 0:
                    margin = total_profit_for_margin / total_sales * 100
                    causes.append(
                        f"Overall profit margin is {margin:.2f}% "
                        f"(profit {total_profit_for_margin:,.2f} on sales {total_sales:,.2f}, "
                        f"using {len(margin_data):,} records with both values)."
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
                    # Normalize per value to support fractional and percentage
                    # encodings in the same column without rescaling valid fractions.
                    d = d.where(d <= 1, d / 100.0)
                    banded = discount_data.copy()
                    banded["__discount_rate"] = d
                    banded["__discount_band"] = pd.cut(
                        banded["__discount_rate"],
                        bins=[
                            -0.000001, 0.10, 0.20, 0.30, 0.40, 0.50, np.inf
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

            # Analyze additional domain-specific categorical dimensions without
            # assuming their names. Skip temporal fields and near-unique IDs.
            known_dimensions = {
                col for col in dimensions.values() if col is not None
            }
            categorical_dimensions = []
            for col in work.columns:
                if col in known_dimensions or col in {
                    profit_col, sales_col, discount_col, quantity_col
                }:
                    continue
                if pd.api.types.is_numeric_dtype(work[col]) or pd.api.types.is_datetime64_any_dtype(work[col]):
                    continue
                normalized_name = str(col).strip().lower()
                if any(token in normalized_name for token in ("date", "time", "timestamp", "period")):
                    continue
                cardinality = work[col].nunique(dropna=True)
                if 2 <= cardinality <= min(50, max(2, int(len(work) * 0.5))):
                    categorical_dimensions.append(col)

            for dimension in categorical_dimensions[:3]:
                grouped = self._group_profit(
                    valid_profit, dimension, profit_col, sales_col
                )
                if len(grouped) < 2:
                    continue
                label = str(dimension).replace("_", " ")
                losses = grouped[grouped["profit"] < 0].head(2)
                if not losses.empty:
                    for value, row in losses.iterrows():
                        causes.append(
                            f"{label.title()} '{value}' has negative combined profit "
                            f"of {row['profit']:,.2f} across {int(row['records']):,} records."
                        )
                else:
                    low_value, low_row = grouped.iloc[0].name, grouped.iloc[0]
                    high_value, high_row = grouped.iloc[-1].name, grouped.iloc[-1]
                    causes.append(
                        f"Across {label}, total profit ranges from "
                        f"{low_row['profit']:,.2f} for '{low_value}' to "
                        f"{high_row['profit']:,.2f} for '{high_value}'."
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
            # Margin numerator and denominator must use the same complete rows.
            temp["__margin_profit"] = temp[profit_col].where(temp[sales_col].notna())
            aggregations["sales"] = (sales_col, "sum")
            aggregations["margin_profit"] = ("__margin_profit", "sum")
        grouped = temp.groupby(dimension, dropna=True).agg(**aggregations)
        if sales_col:
            grouped["margin"] = np.where(
                grouped["sales"] > 0,
                grouped["margin_profit"] / grouped["sales"] * 100,
                np.nan,
            )
        return grouped.sort_values("profit")

    @staticmethod
    def _fallback(df):
        numeric = list(df.select_dtypes(include="number").columns)
        if numeric:
            dimension_names = {
                "year", "month", "quarter", "day", "week", "hour",
                "index", "row_number", "ordinal",
            }
            metric_candidates = [
                col for col in numeric
                if str(col).strip().lower() not in dimension_names
                and not str(col).strip().lower().endswith(("_id", "_key", "_index"))
                and not any(
                    token in str(col).strip().lower()
                    for token in ("date", "time", "timestamp")
                )
            ]
            if not metric_candidates:
                return [
                    "No suitable numeric measure was found for root-cause analysis."
                ]

            metric = metric_candidates[0]
            values = pd.to_numeric(df[metric], errors="coerce").dropna()
            if values.empty:
                return [f"No valid numeric values were available for {metric}."]

            findings = [
                f"{metric} has {len(values):,} valid observations, with a mean of "
                f"{values.mean():,.2f} and a range from {values.min():,.2f} to "
                f"{values.max():,.2f}."
            ]
            dimensions = [
                col for col in df.columns
                if col != metric
                and not pd.api.types.is_numeric_dtype(df[col])
                and not pd.api.types.is_datetime64_any_dtype(df[col])
                and not any(
                    token in str(col).strip().lower()
                    for token in ("date", "time", "timestamp", "period")
                )
            ]
            if dimensions:
                dimension = dimensions[0]
                grouped = (
                    pd.DataFrame({dimension: df[dimension], metric: df[metric]})
                    .dropna()
                    .groupby(dimension)[metric]
                    .agg(["mean", "count"])
                    .sort_values("mean")
                )
                if len(grouped) > 1:
                    low_name, low = grouped.iloc[0].name, grouped.iloc[0]
                    high_name, high = grouped.iloc[-1].name, grouped.iloc[-1]
                    findings.append(
                        f"Across {dimension}, the mean {metric} ranges from "
                        f"{low['mean']:,.2f} for '{low_name}' (n={int(low['count'])}) "
                        f"to {high['mean']:,.2f} for '{high_name}' "
                        f"(n={int(high['count'])}); this comparison identifies a "
                        "difference, not its cause."
                    )
            return findings
        return ["Insufficient numeric data is available for root-cause analysis."]
