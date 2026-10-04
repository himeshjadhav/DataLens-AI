"""
DataLens AI — Semantic Query Enricher
-------------------------------------
Adds deterministic business semantics after the LLM parser.

Current focus:
- HR attrition count
- HR attrition rate / percentage
- top/bottom attrition-rate queries

This layer is intentionally small and non-invasive. It does not replace
the LLM parser; it enriches its output when the meaning is unambiguous.
"""

import re


class SemanticQueryEnricher:

    RATE_WORDS = (
        "rate",
        "percentage",
        "percent",
        "proportion",
        "ratio",
    )

    TOP_WORDS = (
        "highest",
        "highest rate",
        "top",
        "maximum",
        "max",
        "largest",
        "most",
        "greatest",
    )

    BOTTOM_WORDS = (
        "lowest",
        "lowest rate",
        "bottom",
        "minimum",
        "min",
        "smallest",
        "least",
    )

    @classmethod
    def enrich(cls, question: str, parsed: dict, schema: dict) -> dict:
        result = dict(parsed or {})
        q = str(question or "").lower()
        schema = schema or {}

        # ---------------------------------------------------------
        # HR: ATTRITION RATE
        # ---------------------------------------------------------
        #
        # Example:
        # "Which department has the highest employee attrition rate?"
        #
        # The normal parser sees attrition as a categorical column.
        # Here we make the intended calculation explicit:
        #
        #   COUNT(Attrition = Yes) / COUNT(*) * 100
        # ---------------------------------------------------------

        attrition_column = cls._find_column(
            schema,
            preferred=("attrition",),
        )

        if (
            attrition_column
            and "attrition" in q
            and cls._contains_rate_word(q)
        ):
            result["metric"] = attrition_column
            result["aggregation"] = "rate"
            result["semantic_operation"] = "binary_rate"
            result["rate_column"] = attrition_column
            result["positive_value"] = "Yes"
            result["rate_label"] = "Attrition Rate"

            # -----------------------------------------------------
            # DIMENSION RECOVERY
            # -----------------------------------------------------
            #
            # Preserve the parser's dimension and recover an
            # explicit "by <dimension>" phrase if necessary.
            #
            # IMPORTANT:
            # The binary rate column itself (attrition) is NOT a
            # grouping dimension.
            # -----------------------------------------------------

            detected_dimension = cls._dimension_from_question(
                q,
                schema,
            )

            existing_dimensions = (
                result.get("dimensions") or []
            )

            if detected_dimension:
                if (
                    detected_dimension != attrition_column
                    and detected_dimension not in existing_dimensions
                ):
                    existing_dimensions.append(
                        detected_dimension
                    )

            # Remove the binary rate column from dimensions.
            result["dimensions"] = [
                dimension
                for dimension in existing_dimensions
                if str(dimension).lower()
                != str(attrition_column).lower()
            ]

            # -----------------------------------------------------
            # TOP / BOTTOM SEMANTICS
            # -----------------------------------------------------

            if cls._contains_any(
                q,
                cls.TOP_WORDS,
            ):
                result["intent"] = "top_n"
                result["order_by"] = {
                    "field": "attrition_rate",
                    "direction": "desc",
                }

            elif cls._contains_any(
                q,
                cls.BOTTOM_WORDS,
            ):
                result["intent"] = "bottom_n"
                result["order_by"] = {
                    "field": "attrition_rate",
                    "direction": "asc",
                }

            else:
                # A normal rate-by-dimension query is a comparison.
                if result.get("dimensions"):
                    result["intent"] = "compare"
                else:
                    result["intent"] = "aggregate"

        return result

    @staticmethod
    def _dimension_from_question(
        q: str,
        schema: dict,
    ):
        """Recover a category dimension from common natural-language wording."""

        category_columns = (
            schema.get("category_columns", [])
            or []
        )

        # ---------------------------------------------------------
        # Prefer explicit "by <column>" wording.
        # ---------------------------------------------------------

        match = re.search(
            r"\bby\s+([a-zA-Z0-9_ -]+?)(?:\s+rate|\s*$)",
            q,
        )

        if match:
            candidate = match.group(1).strip()

            for column in category_columns:
                readable = (
                    str(column)
                    .lower()
                    .replace("_", " ")
                )

                if (
                    candidate == readable
                    or candidate == str(column).lower()
                ):
                    return column

        # ---------------------------------------------------------
        # Fall back to an exact readable category-column name.
        # ---------------------------------------------------------

        for column in category_columns:
            readable = (
                str(column)
                .lower()
                .replace("_", " ")
            )

            if re.search(
                rf"\b{re.escape(readable)}\b",
                q,
            ):
                return column

        return None

    @staticmethod
    def _contains_rate_word(q: str) -> bool:
        return any(
            re.search(
                rf"\b{re.escape(word)}\b",
                q,
            )
            for word in SemanticQueryEnricher.RATE_WORDS
        )

    @staticmethod
    def _contains_any(
        q: str,
        words,
    ) -> bool:
        return any(
            re.search(
                rf"\b{re.escape(word)}\b",
                q,
            )
            for word in words
        )

    @staticmethod
    def _find_column(
        schema: dict,
        preferred=(),
    ):
        all_columns = []

        for key in (
            "metric_columns",
            "category_columns",
        ):
            all_columns.extend(
                schema.get(key, [])
                or []
            )

        for key in (
            "date_column",
            "entity_column",
            "revenue_column",
            "profit_column",
            "product_column",
            "customer_column",
            "quantity_column",
            "patient_column",
            "diagnosis_column",
            "hospital_column",
            "department_column",
            "transaction_column",
            "account_column",
            "region_column",
        ):
            value = schema.get(key)

            if value:
                all_columns.append(value)

        for wanted in preferred:
            for column in all_columns:
                if (
                    str(column).lower()
                    == wanted.lower()
                ):
                    return column

        return None
