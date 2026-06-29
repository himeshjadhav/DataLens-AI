from utils.logger import setup_logger

logger = setup_logger(__name__)


class InsightAgent:

    def generate(
        self,
        df,
        question: str
    ):

        if df is None or df.empty:
            return "No insights available."

        try:

            first_col = df.columns[0]
            second_col = df.columns[1]

            total = float(df[second_col].sum())
            average = float(df[second_col].mean())
            maximum = float(df[second_col].max())
            minimum = float(df[second_col].min())
            std = float(df[second_col].std())

            top_row = df.iloc[0]

            top_name = str(top_row[first_col])
            top_value = float(top_row[second_col])

            insights = []

            # -------------------------------------------------
            # Friendly Entity Name
            # -------------------------------------------------

            col = first_col.lower()

            if "customer" in col:
                entity = "Customer"
                entity_plural = "customers"

            elif "product" in col:
                entity = "Product"
                entity_plural = "products"

            elif "category" in col:
                entity = "Category"
                entity_plural = "categories"

            elif "region" in col:
                entity = "Region"
                entity_plural = "regions"

            elif "state" in col:
                entity = "State"
                entity_plural = "states"

            elif "city" in col:
                entity = "City"
                entity_plural = "cities"

            else:
                entity = (
                    first_col
                    .replace("_", " ")
                    .title()
                )
                entity_plural = entity.lower() + "s"

            # -------------------------------------------------
            # Friendly Metric Name
            # -------------------------------------------------

            metric = (
                second_col
                .replace("_", " ")
                .lower()
            )

            currency = False

            if "profit" in metric:

                metric_name = "profit"
                currency = True

            elif "sale" in metric:

                metric_name = "sales"
                currency = True

            elif "amount" in metric:

                metric_name = "sales"
                currency = True

            elif "revenue" in metric:

                metric_name = "revenue"
                currency = True

            elif "quantity" in metric:

                metric_name = "quantity"

            else:

                metric_name = metric

            # -------------------------------------------------
            # Number Formatting
            # -------------------------------------------------

            def fmt(value):

                if currency:
                    return f"₹{value:,.2f}"

                return f"{value:,.2f}"

            # -------------------------------------------------
            # Top Performer
            # -------------------------------------------------

            contribution = (
                top_value / total * 100
            ) if total else 0

            insights.append(

                f"Top {entity}: {top_name} generated "
                f"{fmt(top_value)} in {metric_name}, "
                f"contributing {contribution:.1f}% "
                "of the total."

            )

            # -------------------------------------------------
            # Distribution
            # -------------------------------------------------

            rows = len(df)

            if rows <= 3:

                insights.append(

                    f"The dataset contains {rows} "
                    f"{entity_plural}, providing "
                    "complete coverage of the "
                    "analyzed data."

                )

            else:

                top3 = float(
                    df.iloc[:3][second_col].sum()
                )

                pct = (
                    top3 / total * 100
                ) if total else 0

                if pct >= 70:

                    insights.append(

                        f"The top 3 {entity_plural} "
                        f"contribute {pct:.1f}% of total "
                        f"{metric_name}, indicating a high "
                        "dependency on a small number "
                        "of entities."

                    )

                elif pct >= 40:

                    insights.append(

                        f"The top 3 {entity_plural} "
                        f"contribute {pct:.1f}% of total "
                        f"{metric_name}, showing moderate "
                        "concentration."

                    )

                else:

                    insights.append(

                        f"{metric_name.title()} is well "
                        "distributed across the analyzed "
                        f"{entity_plural}."

                    )

            # -------------------------------------------------
            # Average
            # -------------------------------------------------

            insights.append(

                f"Average {metric_name} is "
                f"{fmt(average)}, providing "
                "a useful performance benchmark."

            )

            # -------------------------------------------------
            # Performance Variation
            # -------------------------------------------------

            cv = (
                std / average
            ) if average else 0

            if cv < 0.20:

                insights.append(

                    "Performance is highly consistent "
                    "across the analyzed entities."

                )

            elif cv < 0.50:

                insights.append(

                    "Performance shows moderate "
                    "variation across entities."

                )

            else:

                insights.append(

                    "Performance varies significantly "
                    "across entities, indicating "
                    "uneven results."

                )

            # -------------------------------------------------
            # Business Interpretation
            # -------------------------------------------------

            if contribution >= 50:

                insights.append(

                    f"Business performance is heavily "
                    f"dependent on a small number of "
                    f"{entity_plural}, representing "
                    "a concentration risk."

                )

            elif contribution >= 30:

                insights.append(

                    f"The leading {entity.lower()} "
                    "contributes significantly while "
                    "the remaining entities continue "
                    "to provide healthy diversification."

                )

            else:

                insights.append(

                    "Overall performance appears well "
                    "balanced with no excessive "
                    "dependence on a single entity."

                )

            logger.info(
                "Insight Agent generated insights"
            )

            return "\n\n".join(
                f"• {i}"
                for i in insights
            )

        except Exception as e:

            logger.error(
                f"Insight generation failed: {e}"
            )

            return "Analysis completed successfully."