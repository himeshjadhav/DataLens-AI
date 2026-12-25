"""

SQL Generator Agent — Stage 2



Generates executable DuckDB SQL from structured intent

and detected semantic schema.



Includes:

- Schema-aware metric resolution

- Schema-aware dimension resolution

- Dataset-aware categorical filter resolution

- Healthcare encoded-category support

- Deterministic SQL fallback

- Filter preservation

- Count semantics

- Safe LIMIT handling

- SQL validation

"""



import asyncio
import json

import re

import pandas as pd



from utils.logger import setup_logger

from utils.dataset_store import DatasetStore

from utils.llm_client import generate_response

from agents.sql_validator import SQLValidator





logger = setup_logger(__name__)



store = DatasetStore()





class SQLGeneratorAgent:



    def __init__(self):



        self.client = None

        self.validator = SQLValidator()



    # =====================================================

    # IDENTIFIER

    # =====================================================



    @staticmethod

    def _quote_identifier(value: str) -> str:



        if not value:

            return value



        if value == "*":

            return "*"



        value = str(value)



        if (

            value.startswith('"')

            and value.endswith('"')

        ):

            return value



        return (

            '"'

            + value.replace('"', '""')

            + '"'

        )



    # =====================================================

    # SQL VALUE

    # =====================================================



    @staticmethod

    def _quote_value(value):



        if value is None:

            return "NULL"



        if isinstance(value, bool):



            return (

                "TRUE"

                if value

                else "FALSE"

            )



        if isinstance(

            value,

            (int, float)

        ):



            return str(value)



        value = str(value).strip()



        # Already numeric

        if re.fullmatch(

            r"-?\d+(\.\d+)?",

            value

        ):



            return value



        if value.lower() == "null":

            return "NULL"



        value = value.replace(

            "'",

            "''"

        )



        return f"'{value}'"



    # =====================================================

    # METRIC RESOLUTION

    # =====================================================



    def _resolve_metric(

        self,

        metric: str,

        schema: dict

    ) -> str:



        if not metric:

            return metric



        metric_lower = str(

            metric

        ).lower()



        schema = schema or {}



        aliases = {



            "revenue":

                "revenue_column",



            "sales":

                "revenue_column",



            "amount":

                "revenue_column",



            "total_amount":

                "revenue_column",



            "total_sales":

                "revenue_column",



            "total_revenue":

                "revenue_column",



            "profit":

                "profit_column",



            "margin":

                "profit_column",



            "quantity":

                "quantity_column",



            "qty":

                "quantity_column",



            "units":

                "quantity_column",



            "patient":

                "patient_column",



            "patients":

                "patient_column",



            "customer":

                "customer_column",



            "product":

                "product_column",



            "region":

                "region_column",



            "department":

                "department_column",



            "diagnosis":

                "diagnosis_column",



            "hospital":

                "hospital_column",



            "transaction":

                "transaction_column",



            "account":

                "account_column",

        }



        if metric_lower in aliases:



            resolved = schema.get(

                aliases[metric_lower]

            )



            if resolved:

                return resolved



        # Semantic field reference

        if metric_lower.endswith(

            "_column"

        ):



            resolved = schema.get(

                metric_lower

            )



            if resolved:

                return resolved



        # Already physical column

        all_columns = set()



        for key, value in schema.items():



            if (

                key.endswith("_column")

                and value

            ):



                all_columns.add(

                    str(value).lower()

                )



            if key.endswith("_columns"):



                for item in value or []:



                    all_columns.add(

                        str(item).lower()

                    )



        if metric_lower in all_columns:

            return metric



        return metric

        # =====================================================
    # NUMERIC METRIC VALIDATION
    # =====================================================

    def _is_numeric_metric(self, dataset_id, metric, schema=None):
        """Check the actual dataset dtype before SUM or AVG."""

        if not metric or metric == "*":
            return False

        schema = schema or {}
        try:
            meta = store.get_meta(dataset_id)
            df = meta.get("df") if meta else None

            if df is not None:
                actual_column = next(
                    (
                        col for col in df.columns
                        if str(col).strip().lower()
                        == str(metric).strip().lower()
                    ),
                    None,
                )

                if actual_column is not None:
                    if not pd.api.types.is_numeric_dtype(df[actual_column]):
                        return False

                    # Numeric-coded categories remain protected, but clear
                    # measures can override a stale category classification.
                    is_category = any(
                        str(column).strip().lower() == str(actual_column).strip().lower()
                        for column in (schema.get("category_columns", []) or [])
                    )
                    metric_parts = set(re.findall(r"[a-z0-9]+", str(actual_column).lower()))
                    semantic_measure = bool(metric_parts & {
                        "amount", "sales", "revenue", "profit", "income",
                        "salary", "wage", "cost", "price", "quantity", "qty",
                        "balance", "distance", "weight", "height", "duration",
                        "hours", "age", "rate", "percent", "ratio", "score",
                        "deposit", "stay", "visitor", "visitors",
                    })
                    return not is_category or semantic_measure

        except Exception as exc:
            logger.debug("Metric dtype inspection skipped: %s", exc)

        metric_columns = schema.get("metric_columns", []) or []

        return any(
            str(col).strip().lower() == str(metric).strip().lower()
            for col in metric_columns
        )



    # =====================================================

    # DIMENSION RESOLUTION

    # =====================================================



    def _resolve_dimension(

        self,

        dimension: str,

        schema: dict

    ) -> str:



        if not dimension:

            return dimension



        dimension_lower = str(

            dimension

        ).lower()



        aliases = {



            "patient":

                "patient_column",



            "patients":

                "patient_column",



            "customer":

                "customer_column",



            "product":

                "product_column",



            "region":

                "region_column",



            "department":

                "department_column",



            "diagnosis":

                "diagnosis_column",



            "hospital":

                "hospital_column",

        }



        if dimension_lower in aliases:



            resolved = schema.get(

                aliases[dimension_lower]

            )



            if resolved:

                return resolved



        return dimension



    # =====================================================

    # HEALTHCARE ENCODED VALUE MAPPING

    # =====================================================



    @staticmethod

    def _healthcare_encoded_value(

        column: str,

        value

    ):

        """

        Resolve common encoded values from the

        healthcare dataset being used by DataLens.



        This is intentionally restricted to known

        healthcare categorical fields.



        Returns:

            encoded numeric value

            or None

        """



        if value is None:

            return None



        column = str(

            column

        ).lower().strip()



        value_lower = str(

            value

        ).lower().strip()



        mappings = {



            # -------------------------------------------------

            # Hospital Synthetic / Hospital Admission Dataset

            # -------------------------------------------------



            "type_of_admission": {



                "emergency": 1,

                "trauma": 2,

                "urgent": 3,



            },



            "severity_of_illness": {



                "minor": 1,

                "moderate": 2,

                "severe": 2,

                "extreme": 3,



            },



        }



        column_mapping = mappings.get(

            column

        )



        if not column_mapping:

            return None



        return column_mapping.get(

            value_lower

        )



    # =====================================================

    # RESOLVE FILTER VALUE

    # =====================================================



    def _resolve_filter_value(

        self,

        dataset_id: str,

        column: str,

        value

    ):

        """

        Resolve a natural-language filter value.



        Resolution order:

        1. Lists / tuples are resolved recursively

        2. Numeric and boolean values are preserved

        3. Exact value lookup from the loaded dataset

        4. Known healthcare encoded value mapping

        5. Original value is returned



        This implementation intentionally does not depend on

        DatasetStore.resolve_categorical_value().

        """



        if value is None:

            return None



        # -------------------------------------------------

        # LIST / TUPLE

        # -------------------------------------------------



        if isinstance(value, (list, tuple)):

            return [

                self._resolve_filter_value(

                    dataset_id,

                    column,

                    item

                )

                for item in value

            ]



        # -------------------------------------------------

        # BOOLEAN

        # -------------------------------------------------



        if isinstance(value, bool):

            return value



        # -------------------------------------------------

        # NUMERIC

        # -------------------------------------------------



        if isinstance(value, (int, float)):

            return value



        value_str = str(value).strip()



        if not value_str:

            return value



        # -------------------------------------------------

        # DATASET-AWARE RESOLUTION

        # -------------------------------------------------



        try:

            meta = store.get_meta(dataset_id)



            if meta:

                df = meta.get("df")



                if df is not None and column in df.columns:



                    series = df[column]



                    # -----------------------------------------

                    # Numeric physical column

                    # -----------------------------------------



                    if pd.api.types.is_numeric_dtype(series):



                        numeric_value = pd.to_numeric(

                            value_str,

                            errors="coerce"

                        )



                        if pd.notna(numeric_value):

                            return numeric_value



                    # -----------------------------------------

                    # Categorical / string column

                    # -----------------------------------------



                    else:



                        value_lower = value_str.strip().rstrip(".,!?;:").casefold()



                        for actual_value in series.dropna().unique():



                            if (

                                str(actual_value).strip().rstrip(".,!?;:").casefold()

                                == value_lower

                            ):



                                logger.info(

                                    f"Dataset value resolved: "

                                    f"{column}={value} -> {actual_value}"

                                )



                                return actual_value



        except Exception as e:



            logger.debug(

                f"Dataset value lookup skipped: {e}"

            )



        # -------------------------------------------------

        # HEALTHCARE ENCODED VALUES

        # -------------------------------------------------



        healthcare_value = (

            self._healthcare_encoded_value(

                column,

                value

            )

        )



        if healthcare_value is not None:



            logger.info(

                f"Healthcare encoded value resolved: "

                f"{column}={value} -> {healthcare_value}"

            )



            return healthcare_value



        # -------------------------------------------------

        # ORIGINAL VALUE

        # -------------------------------------------------



        return value



    # =====================================================

    # FILTER SQL

    # =====================================================



    def _build_filters(

        self,

        filters,

        schema,

        dataset_id

    ) -> str:



        if not filters:

            return ""



        conditions = []

        try:
            dataset_meta = store.get_meta(dataset_id) or {}
            dataset_df = dataset_meta.get("df")
        except Exception:
            dataset_df = None

        invalid_numeric_value = object()

        def resolve_filter_value_checked(column_name, raw_value):
            resolved = self._resolve_filter_value(
                dataset_id,
                column_name,
                raw_value,
            )
            if (
                dataset_df is not None
                and column_name in dataset_df.columns
                and pd.api.types.is_numeric_dtype(dataset_df[column_name])
                and pd.isna(pd.to_numeric(resolved, errors="coerce"))
            ):
                logger.warning(
                    "Ignoring non-numeric filter value %r for numeric column %s",
                    raw_value,
                    column_name,
                )
                return invalid_numeric_value
            return resolved



        for item in filters:



            if not isinstance(

                item,

                dict

            ):

                continue



            column = item.get(

                "column"

            )



            operator = str(

                item.get(

                    "operator",

                    "="

                )

            ).upper().strip()



            value = item.get(

                "value"

            )



            if not column:

                continue



            column = self._resolve_dimension(

                column,

                schema

            )



            column_sql = (

                self._quote_identifier(

                    column

                )

            )



            # -------------------------------------------------

            # BETWEEN

            # -------------------------------------------------



            if operator == "BETWEEN":



                if (

                    isinstance(

                        value,

                        (list, tuple)

                    )

                    and len(value) >= 2

                ):



                    first = resolve_filter_value_checked(column, value[0])



                    second = resolve_filter_value_checked(column, value[1])

                    if first is invalid_numeric_value or second is invalid_numeric_value:
                        continue



                    conditions.append(

                        f"{column_sql} BETWEEN "

                        f"{self._quote_value(first)} "

                        f"AND "

                        f"{self._quote_value(second)}"

                    )



                continue



            # -------------------------------------------------

            # IN

            # -------------------------------------------------



            if operator in {"IN", "NOT IN"}:



                values = value



                if not isinstance(

                    values,

                    (list, tuple)

                ):



                    values = [

                        x.strip()

                        for x in str(

                            values

                        ).split(",")

                    ]



                if values:



                    resolved_values = [
                        resolved
                        for x in values
                        if (resolved := resolve_filter_value_checked(column, x))
                        is not invalid_numeric_value
                    ]

                    if not resolved_values:
                        continue



                    value_sql = ", ".join(

                        self._quote_value(

                            x

                        )

                        for x in resolved_values

                    )



                    conditions.append(

                        f"{column_sql} {operator} "

                        f"({value_sql})"

                    )



                continue



            # -------------------------------------------------

            # LIKE

            # -------------------------------------------------



            if operator == "LIKE":



                conditions.append(

                    f"{column_sql} LIKE "

                    f"{self._quote_value(value)}"

                )



                continue



            # -------------------------------------------------

            # NULL

            # -------------------------------------------------



            if (

                value is None

                or str(value).lower()

                == "null"

            ):



                if operator in {

                    "=",

                    "IS"

                }:



                    conditions.append(

                        f"{column_sql} IS NULL"

                    )



                elif operator in {

                    "!=",

                    "<>",

                    "IS NOT"

                }:



                    conditions.append(

                        f"{column_sql} IS NOT NULL"

                    )



                continue



            # -------------------------------------------------

            # NORMAL COMPARISON

            # -------------------------------------------------



            allowed_operators = {

                "=",

                "!=",

                "<>",

                ">",

                "<",

                ">=",

                "<="

            }



            if operator not in allowed_operators:

                operator = "="



            resolved_value = resolve_filter_value_checked(column, value)

            if resolved_value is invalid_numeric_value:
                continue



            value_sql = (

                self._quote_value(

                    resolved_value

                )

            )



            conditions.append(

                f"{column_sql} "

                f"{operator} "

                f"{value_sql}"

            )



        if not conditions:

            return ""



        return (

            "WHERE "

            + " AND ".join(

                conditions

            )

        )



    # =====================================================

    # CHECK FILTERS IN GENERATED SQL

    # =====================================================



    def _filters_present(self, sql: str, filters, schema, dataset_id) -> bool:
        """Confirm every parsed filter expression appears in the WHERE clause."""
        if not filters:
            return True

        where_match = re.search(
            r"\bWHERE\b(.*?)(?=\bGROUP\s+BY\b|\bORDER\s+BY\b|\bLIMIT\b|$)",
            str(sql),
            flags=re.IGNORECASE | re.DOTALL,
        )
        if not where_match:
            return False

        where_clause = re.sub(r"\s+", " ", where_match.group(1)).strip().lower()
        for item in filters:
            if not isinstance(item, dict) or not item.get("column"):
                continue
            expected = self._build_filters([item], schema, dataset_id)
            if not expected:
                return False
            expression = re.sub(r"\s+", " ", expected[5:]).strip().lower()
            if expression not in where_clause:
                return False
        return True


    # =====================================================

    # GENERATE

    # =====================================================


    async def generate(

        self,

        question: str,

        parsed_intent: dict,

        dataset_id: str,

        schema: dict

    ) -> str:



        schema = schema or {}



        table_name = (

            store.get_table_name(

                dataset_id

            )

        )



        schema_summary = (

            store.get_schema_summary(

                dataset_id

            )

        )



        parsed_intent = dict(

            parsed_intent or {}

        )



        intent_type = (

            parsed_intent.get(

                "intent",

                "aggregate"

            )

        )

        if intent_type == "trend":
            q = str(question or "").lower()
            granularity_patterns = (
                ("quarter", r"\bquarter(?:ly)?\b"),
                ("month", r"\bmonth(?:ly)?\b"),
                ("week", r"\bweek(?:ly)?\b"),
                ("year", r"\byears?\b|\byearly\b|\bannual(?:ly)?\b"),
                ("day", r"\bdaily\b|\bby day\b"),
            )
            parsed_intent["trend_granularity"] = next(
                (
                    granularity
                    for granularity, pattern in granularity_patterns
                    if re.search(pattern, q)
                ),
                "day",
            )



        # -------------------------------------------------

        # SCHEMA QUESTION

        # -------------------------------------------------



        if intent_type == "schema_question":



            raise ValueError(

                "Schema question does not require SQL."

            )



        # -------------------------------------------------

        # COUNT SEMANTICS

        # -------------------------------------------------



        if (

            intent_type == "count"

            or str(

                parsed_intent.get(

                    "aggregation",

                    ""

                )

            ).lower()

            == "count"

        ):



            metric = parsed_intent.get(

                "metric"

            )



            if (

                "patient" in question.lower()

                and schema.get(

                    "patient_column"

                )

            ):



                metric = schema[

                    "patient_column"

                ]



            elif (

                not metric

                and schema.get(

                    "entity_column"

                )

            ):



                metric = schema[

                    "entity_column"

                ]



            parsed_intent[

                "metric"

            ] = metric or "*"



            parsed_intent[

                "aggregation"

            ] = "count"



        else:



            parsed_intent[

                "metric"

            ] = self._resolve_metric(

                parsed_intent.get(

                    "metric"

                ),

                schema

            )



        # -------------------------------------------------

        # RESOLVE DIMENSIONS

        # -------------------------------------------------



        dimensions = []



        for dimension in (

            parsed_intent.get(

                "dimensions",

                []

            ) or []

        ):



            resolved = (

                self._resolve_dimension(

                    dimension,

                    schema

                )

            )



            if resolved:



                dimensions.append(

                    resolved

                )



        # Reconcile explicit dimensions against the question text. Semantic
        # enrichment can omit dimensions even when the parser identified them;
        # schema-backed matching keeps SQL grouping faithful to the request.
        question_text_lower = str(question or "").casefold()
        grouping_match = re.search(
            r"\b(?:by|across|per|for each|in each|for every|grouped by|broken down by)\b(.+)$",
            question_text_lower,
        )
        grouping_text = grouping_match.group(1) if grouping_match else ""
        subject_text = question_text_lower[:grouping_match.start()] if grouping_match else ""

        def explicitly_mentions_dimension(column, text):
            readable = re.sub(r"[_-]+", " ", str(column).strip().casefold())
            words = readable.split()
            if not words:
                return False
            variants = [words]
            plural = list(words)
            plural[-1] = plural[-1][:-1] + "ies" if plural[-1].endswith("y") else plural[-1] + "s"
            variants.append(plural)
            return any(
                re.search(
                    r"\b" + r"[\s_-]+".join(re.escape(word) for word in variant) + r"\b",
                    text,
                )
                for variant in variants
            )

        schema_dimensions = list(schema.get("category_columns", []) or [])
        try:
            dataset_meta = store.get_meta(dataset_id) or {}
            dataset_df = dataset_meta.get("df")
            if dataset_df is not None:
                schema_dimensions.extend(
                    str(column)
                    for column in dataset_df.columns
                    if not pd.api.types.is_numeric_dtype(dataset_df[column])
                )
        except Exception as exc:
            logger.debug("Question dimension inspection skipped: %s", exc)
        schema_dimensions = list(dict.fromkeys(schema_dimensions))
        if schema.get("date_column"):
            schema_dimensions.append(schema["date_column"])
        for column in schema_dimensions:
            if explicitly_mentions_dimension(column, grouping_text) or (
                parsed_intent.get("intent") in {"top_n", "bottom_n"}
                and explicitly_mentions_dimension(column, subject_text)
            ):
                resolved = self._resolve_dimension(str(column), schema)
                if resolved and resolved not in dimensions:
                    dimensions.append(resolved)

        if re.search(r"\bovertime\s+status\b", question_text_lower):
            overtime_column = next(
                (
                    str(column) for column in schema_dimensions
                    if re.sub(r"[^a-z0-9]+", "", str(column).casefold()) == "overtime"
                ),
                None,
            )
            if not overtime_column:
                try:
                    meta = store.get_meta(dataset_id) or {}
                    df = meta.get("df")
                    if df is not None:
                        overtime_column = next(
                            (
                                str(column) for column in df.columns
                                if re.sub(r"[^a-z0-9]+", "", str(column).casefold()) == "overtime"
                            ),
                            None,
                        )
                except Exception as exc:
                    logger.debug("Overtime dimension inspection skipped: %s", exc)
            if overtime_column and overtime_column not in dimensions:
                dimensions.append(overtime_column)

        if (
            re.search(r"\bsub[\s_-]*categor(?:y|ies)\b", question_text_lower)
            and not re.search(r"(?<![a-z0-9_-])categor(?:y|ies)\b", question_text_lower)
        ):
            dimensions = [
                dimension for dimension in dimensions
                if re.sub(r"[^a-z0-9]+", "", str(dimension).casefold()) != "category"
            ]

        metric = parsed_intent.get("metric")
        if metric and str(parsed_intent.get("aggregation", "")).lower() in {"sum", "avg", "min", "max"}:
            metric_key = re.sub(r"[^a-z0-9]+", "", str(metric).casefold())
            dimensions = [
                dimension for dimension in dimensions
                if re.sub(r"[^a-z0-9]+", "", str(dimension).casefold()) != metric_key
            ]

        parsed_intent[

            "dimensions"

        ] = dimensions



        # -------------------------------------------------

        # FILTERS

        # -------------------------------------------------



        filters = (

            parsed_intent.get(

                "filters",

                []

            )

            or []

        )



        # Recover an explicit department mentioned in the question when
        # the parser/LLM omitted that filter. This is dataset-aware and only
        # runs when the loaded dataset actually contains a department column.
        question_lower = str(question or "").lower()
        department_column = None
        department_df = None

        try:
            meta = store.get_meta(dataset_id)
            department_df = meta.get("df") if meta else None
            if department_df is not None:
                department_column = next(
                    (
                        str(column)
                        for column in department_df.columns
                        if str(column).strip().lower() == "department"
                    ),
                    None,
                )
        except Exception as exc:
            logger.debug("Department schema inspection skipped: %s", exc)

        if department_column and department_df is not None:
            def _normalise_text(value):
                return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()

            # Treat a semantic alias (e.g. "department") as the same physical
            # filter column to avoid inserting duplicate department filters.
            has_department_filter = any(
                isinstance(item, dict)
                and str(
                    self._resolve_dimension(
                        item.get("column", ""),
                        schema
                    ) or item.get("column", "")
                ).strip().lower() == department_column.lower()
                for item in filters
            )

            if not has_department_filter:
                normalized_question = f" {_normalise_text(question_lower)} "
                department_values = [
                    value
                    for value in department_df[department_column].dropna().unique()
                    if str(value).strip()
                ]

                # Prefer the longest matching category name so multi-word
                # department names are not confused with shorter names.
                department_values.sort(
                    key=lambda value: len(_normalise_text(value)),
                    reverse=True,
                )

                for department_value in department_values:
                    normalized_value = _normalise_text(department_value)
                    if normalized_value and (
                        f" {normalized_value} " in normalized_question
                    ):
                        filters.append({
                            "column": department_column,
                            "operator": "=",
                            "value": department_value,
                        })
                        logger.info(
                            "Recovered department filter from question: %s=%s",
                            department_column,
                            department_value,
                        )
                        break

        # Recover explicit categorical values even when the question omits
        # the column name (for example, "total sales for Furniture"). Limit
        # this to low-cardinality text fields and clear filter prepositions
        # so ordinary mentions such as "sales by region" do not become filters.
        if department_df is not None:
            def _normalize_filter_text(value):
                return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()

            existing_filter_columns = {
                str(item.get("column", "")).strip().casefold()
                for item in filters
                if isinstance(item, dict)
            }
            normalized_question = _normalize_filter_text(question_lower)
            categorical_matches = []
            for column in department_df.columns:
                column = str(column)
                if column.casefold() in existing_filter_columns:
                    continue
                series = department_df[column]
                if pd.api.types.is_numeric_dtype(series) or series.nunique(dropna=True) > 50:
                    continue
                values = sorted(
                    (value for value in series.dropna().unique() if len(_normalize_filter_text(value)) >= 4),
                    key=lambda value: len(_normalize_filter_text(value)),
                    reverse=True,
                )
                for value in values:
                    normalized_value = _normalize_filter_text(value)
                    if re.search(
                        rf"\b(?:for|in|where|with|from)\s+{re.escape(normalized_value)}\b",
                        normalized_question,
                    ):
                        categorical_matches.append((column, value))
                        break

            if len(categorical_matches) == 1:
                column, value = categorical_matches[0]
                filters.append({"column": column, "operator": "=", "value": value})
                logger.info(
                    "Recovered categorical filter from question: %s=%s",
                    column,
                    value,
                )

        # Infer attrition filtering for employee-left questions.
        # Preserve existing filters, such as Department = 'Sales'.
        asks_who_left = (
            any(
                term in question_lower
                for term in (
                    "left", "leaving", "leave", "resigned",
                    "resignation", "quit", "quitting",
                )
            )
            and any(
                term in question_lower
                for term in ("employee", "employees", "staff", "worker", "workers")
            )
        )

        # A rate must use the full eligible population as its denominator;
        # do not turn a percentage question into a filtered count query.
        asks_for_rate = (
            any(
                term in question_lower
                for term in ("percentage", "percent", "rate", "proportion")
            )
            or parsed_intent.get("semantic_operation") == "binary_rate"
        )

        # Comparison/distribution questions must include both Attrition values.
        # Examples: "stayed versus left", "attrition distribution", or
        # "show a pie chart of employees who stayed and left".
        asks_attrition_comparison = (
            (
                any(
                term in question_lower
                for term in (
                    "versus", " vs ", "compare", "comparison",
                    "distribution", "breakdown", "stayed", "stay",
                    "both", "pie chart", "donut chart",
                )
                )
                or (
                    "attrition" in question_lower
                    and re.search(r"\b(?:count|number of|how many)\b", question_lower)
                    and re.search(r"\b(?:by|across|per|for each|in each)\b.+\battrition\b", question_lower)
                )
            )
            and any(
                term in question_lower
                for term in ("attrition", "employee", "employees", "left", "stayed", "stay")
            )
        )

        if asks_attrition_comparison:
            grouping_match = re.search(
                r"\b(?:by|across|per|for each|in each|for every|grouped by|broken down by)\b(.+)$",
                question_lower,
            )
            if grouping_match:
                requested_grouping = grouping_match.group(1)
                for column in schema.get("category_columns", []) or []:
                    if explicitly_mentions_dimension(column, requested_grouping):
                        resolved = self._resolve_dimension(str(column), schema)
                        if resolved and resolved not in dimensions:
                            dimensions.append(resolved)

            # Find the physical Attrition column from the semantic schema or data.
            attrition_column = None
            for key, value in schema.items():
                if not isinstance(value, str) or not value.strip():
                    continue
                if key.lower() == "attrition_column" or value.strip().lower() == "attrition":
                    attrition_column = value.strip()
                    break

            if not attrition_column:
                try:
                    meta = store.get_meta(dataset_id)
                    df = meta.get("df") if meta else None
                    if df is not None:
                        attrition_column = next(
                            (str(column) for column in df.columns
                             if str(column).strip().lower() == "attrition"),
                            None,
                        )
                except Exception as exc:
                    logger.debug("Dataset attrition inspection skipped: %s", exc)

            if attrition_column:
                # Remove only Attrition filters; keep unrelated filters such as Department.
                filters = [
                    item for item in filters
                    if not (
                        isinstance(item, dict)
                        and str(item.get("column", "")).strip().lower() == attrition_column.lower()
                    )
                ]
                if attrition_column not in dimensions:
                    dimensions.append(attrition_column)
                parsed_intent["dimensions"] = dimensions
                parsed_intent["metric"] = "*"
                parsed_intent["aggregation"] = "count"
                parsed_intent["intent"] = "aggregate"
                parsed_intent.pop("semantic_operation", None)
                parsed_intent.pop("rate_column", None)
                logger.info("Configured attrition comparison grouped by %s", attrition_column)

        elif asks_who_left and not asks_for_rate:
            attrition_column = None

            for key, value in schema.items():
                if not isinstance(value, str) or not value.strip():
                    continue
                if (
                    key.lower() == "attrition_column"
                    or value.strip().lower() == "attrition"
                ):
                    attrition_column = value.strip()
                    break

            # If semantic schema has no mapping, inspect the loaded dataset.
            if not attrition_column:
                try:
                    meta = store.get_meta(dataset_id)
                    df = meta.get("df") if meta else None
                    if df is not None:
                        attrition_column = next(
                            (
                                str(column)
                                for column in df.columns
                                if str(column).strip().lower() == "attrition"
                            ),
                            None,
                        )
                except Exception as exc:
                    logger.debug("Dataset schema inspection skipped: %s", exc)

            if attrition_column:
                # Keep existing filters. Add Attrition = Yes only if missing.
                has_attrition_filter = any(
                    isinstance(item, dict)
                    and str(item.get("column", "")).strip().lower()
                    == attrition_column.lower()
                    for item in filters
                )

                if not has_attrition_filter:
                    filters.append({
                        "column": attrition_column,
                        "operator": "=",
                        "value": "Yes",
                    })

                # A direct count question should return one scalar result.
                if any(
                    term in question_lower
                    for term in ("how many", "number of", "count of")
                ):
                    parsed_intent["intent"] = "count"
                    parsed_intent["aggregation"] = "count"
                    parsed_intent["metric"] = "*"
                    parsed_intent["dimensions"] = []
                    dimensions = []

                logger.info(
                    "Applied employee attrition filter while preserving existing filters"
                )

        parsed_intent["filters"] = filters


        if intent_type == "detail":
            where_sql = self._build_filters(filters, schema, dataset_id)
            try:
                limit = max(1, min(int(parsed_intent.get("limit") or 100), 500))
            except (TypeError, ValueError):
                limit = 100
            sql = f"SELECT * FROM {table_name}\n{where_sql}\nLIMIT {limit}"
            logger.info("SQL generated using deterministic filtered-row semantics")
            return self.validator.validate(sql)


        # Deterministic HR attrition profile: show the employee population,
        # leavers, and rate for each requested demographic/work dimension.
        asks_hr_attrition_analysis = (
            "attrition" in question_lower
            and bool(dimensions)
            and not asks_attrition_comparison
            and not asks_who_left
            and parsed_intent.get("semantic_operation") != "binary_rate"
        )
        if asks_hr_attrition_analysis:
            attrition_column = next(
                (
                    str(value).strip()
                    for key, value in schema.items()
                    if isinstance(value, str)
                    and value.strip()
                    and (
                        key.lower() == "attrition_column"
                        or value.strip().lower() == "attrition"
                    )
                ),
                None,
            )
            if not attrition_column:
                try:
                    meta = store.get_meta(dataset_id)
                    df = meta.get("df") if meta else None
                    if df is not None:
                        attrition_column = next(
                            (
                                str(column)
                                for column in df.columns
                                if str(column).strip().lower() == "attrition"
                            ),
                            None,
                        )
                except Exception as exc:
                    logger.debug("Dataset attrition inspection skipped: %s", exc)

            if attrition_column:
                # Preserve explicit Attrition filters along with all other
                # parsed filters; user-requested scope must not be discarded.
                parsed_intent["filters"] = filters
                resolved_dims = list(dict.fromkeys(
                    self._resolve_dimension(d, schema) for d in dimensions if d
                ))
                dim_sql = ", ".join(
                    self._quote_identifier(d) for d in resolved_dims
                )
                attrition_sql = self._quote_identifier(attrition_column)
                where_sql = self._build_filters(filters, schema, dataset_id)
                select_dims = f"{dim_sql},\n    " if dim_sql else ""
                group_sql = f"GROUP BY {dim_sql}" if dim_sql else ""
                order_sql = "ORDER BY attrition_rate DESC" if dim_sql else ""
                limit = parsed_intent.get("limit", 10) or 10
                try:
                    limit = max(1, min(int(limit), 100))
                except (TypeError, ValueError):
                    limit = 10
                sql = f"""
SELECT
    {select_dims}COUNT(*) AS total_employees,
    SUM(
        CASE
            WHEN LOWER(TRIM(CAST({attrition_sql} AS VARCHAR))) = 'yes'
            THEN 1
            ELSE 0
        END
    ) AS employees_left,
    100.0 * SUM(
        CASE
            WHEN LOWER(TRIM(CAST({attrition_sql} AS VARCHAR))) = 'yes'
            THEN 1
            ELSE 0
        END
    )
        / NULLIF(COUNT(*), 0) AS attrition_rate
FROM {table_name}
{where_sql}
{group_sql}
{order_sql}
LIMIT {limit}
""".strip()
                return self.validator.validate(sql)


        # -------------------------------------------------

        # -------------------------------------------------
        # DETERMINISTIC BINARY RATE
        # -------------------------------------------------

        if parsed_intent.get("semantic_operation") == "binary_rate":

            rate_column = parsed_intent.get("rate_column")
            positive_value = parsed_intent.get("positive_value", "Yes")

            # The semantic enricher may include the binary rate column
            # itself as a dimension. It must not be grouped by.
            rate_dimensions = [
                d
                for d in dimensions
                if str(d).lower() != str(rate_column).lower()
            ]

            limit = parsed_intent.get("limit", 10) or 10

            try:
                limit = max(1, min(int(limit), 100))
            except Exception:
                limit = 10

            order_by = parsed_intent.get("order_by", {}) or {}
            direction = str(order_by.get("direction", "DESC")).upper()

            if direction not in {"ASC", "DESC"}:
                direction = "DESC"

            if not rate_column:
                raise ValueError(
                    "Binary rate requested but no rate column was detected."
                )

            rate_column_sql = self._quote_identifier(rate_column)
            positive_value_sql = self._quote_value(positive_value)
            is_positive_sql = (
                f"LOWER(TRIM(CAST({rate_column_sql} AS VARCHAR))) = "
                f"LOWER(TRIM(CAST({positive_value_sql} AS VARCHAR)))"
            )

            # Preserve all parsed filters.
            where_sql = self._build_filters(
                filters,
                schema,
                dataset_id
            )

            if rate_dimensions:
                dimension_sql = ", ".join(
                    self._quote_identifier(d)
                    for d in rate_dimensions
                )

                sql = f"""
SELECT
    {dimension_sql},
    100.0 * SUM(
        CASE
            WHEN {is_positive_sql}
            THEN 1
            ELSE 0
        END
    ) / NULLIF(COUNT(*), 0) AS attrition_rate
FROM {table_name}
{where_sql}
GROUP BY {dimension_sql}
ORDER BY attrition_rate {direction}
LIMIT {limit}
""".strip()
            else:
                sql = f"""
SELECT
    100.0 * SUM(
        CASE
            WHEN {is_positive_sql}
            THEN 1
            ELSE 0
        END
    ) / NULLIF(COUNT(*), 0) AS attrition_rate
FROM {table_name}
{where_sql}
LIMIT 1
""".strip()

            logger.info(
                "SQL generated using deterministic binary-rate semantics"
            )

            sql = self.validator.validate(sql)

            logger.info(
                f"SQL generated: {sql[:300]}"
            )

            return sql

        # Trend SQL uses a single deterministic date expression in SELECT,
        # GROUP BY, and ORDER BY. This avoids invalid LLM SQL that selects a raw
        # date while grouping by extracted month/year parts.
        if intent_type == "trend":
            sql = self._template_sql(
                parsed_intent,
                table_name,
                schema,
                dataset_id,
            )
            return self.validator.validate(sql)

        # Compile standard parsed intents directly. The parser already mapped
        # the question to a metric, dimensions, aggregation, and filters, so a
        # second model call to translate that structure into SQL is redundant.
        # Unsupported intent types still use the LLM path below.
        if intent_type in {
            "aggregate",
            "count",
            "top_n",
            "bottom_n",
            "distribution",
        }:
            try:
                sql = self._template_sql(
                    parsed_intent,
                    table_name,
                    schema,
                    dataset_id,
                )
                sql = self.validator.validate(sql)
                logger.info(
                    "SQL generated deterministically from parsed intent (%s)",
                    intent_type,
                )
                return sql
            except Exception as exc:
                logger.warning(
                    "Deterministic SQL compilation failed for %s; using LLM fallback: %s",
                    intent_type,
                    exc,
                )


        # PROMPT
        # -------------------------------------------------



        prompt = f"""

You are an expert DuckDB SQL generator.



Table:

{table_name}



Dataset semantic schema:

{json.dumps(schema, default=str)}



Physical schema:

{schema_summary}



Parsed intent:

{json.dumps(parsed_intent, default=str)}



User question:

{question}



CRITICAL FILTER RULE:



The parsed intent contains filters.



EVERY filter in parsed_intent["filters"] MUST appear

in the generated SQL as a WHERE condition.



Do NOT ignore filters.



If the physical dataset stores categorical values

using numeric encodings, use the physical schema and

dataset semantics to determine the correct encoded value.



Example:



If the user asks for emergency admissions and the

physical dataset represents type_of_admission using

numeric categorical values, generate the correct

numeric comparison rather than comparing an INT column

with the string 'emergency'.



Rules:



1. Generate ONLY valid DuckDB SQL.

2. Use only columns that exist in the physical schema.

3. Never invent column names.

4. Use the semantic schema to map business terms.

5. IDs must not be summed.

6. For "how many patients", use COUNT(patient column).

7. For "how many rows", use COUNT(*).

8. Use SUM only for genuine numeric measures.

9. Use AVG for average questions.

10. Use GROUP BY for dimensional questions.

11. Use the detected date column for trends.

12. Apply ALL parsed filters.

13. Never silently remove a parsed filter.

14. Never use LIMIT greater than 100.

15. Never leave ORDER BY incomplete.

16. Never use markdown.

17. Never add explanations.

18. Never add a semicolon.



Return SQL only.

"""



        try:



            sql = await asyncio.to_thread(
                generate_response,
                prompt,
                768,
            )



            sql = (

                sql

                .replace(

                    "```sql",

                    ""

                )

                .replace(

                    "```",

                    ""

                )

                .strip()

                .rstrip(";")

            )

            # Guard the LLM path against numeric aggregates on categorical columns.
            metric = parsed_intent.get("metric")
            aggregation = str(parsed_intent.get("aggregation", "")).lower()
            if (
                metric
                and metric != "*"
                and aggregation in {"sum", "avg", "min", "max"}
                and not self._is_numeric_metric(dataset_id, metric, schema)
            ):
                logger.warning(
                    "Non-numeric metric detected for %s. Using deterministic template.",
                    aggregation,
                )
                sql = self._template_sql(
                    parsed_intent, table_name, schema, dataset_id
                )



            logger.info(

                f"LLM generated SQL: "

                f"{sql[:300]}"

            )



            # -------------------------------------------------

            # FILTER VALIDATION

            # -------------------------------------------------



            if not self._filters_present(
                sql,
                filters,
                schema,
                dataset_id,
            ):



                logger.warning(

                    "Generated SQL is missing "

                    "one or more parsed filters. "

                    "Using deterministic template."

                )



                sql = self._template_sql(

                    parsed_intent,

                    table_name,

                    schema,

                    dataset_id

                )



            # -------------------------------------------------

            # COUNT REPAIR

            # -------------------------------------------------



            elif (

                parsed_intent.get(

                    "aggregation"

                )

                == "count"

            ):



                sql = self._template_sql(

                    parsed_intent,

                    table_name,

                    schema,

                    dataset_id

                )



            else:



                # -------------------------------------------------

                # INCOMPLETE ORDER BY

                # -------------------------------------------------



                if re.search(

                    r"ORDER\s+BY\s*$",

                    sql,

                    flags=re.IGNORECASE

                ):



                    sql = self._template_sql(

                        parsed_intent,

                        table_name,

                        schema,

                        dataset_id

                    )



            # -------------------------------------------------

            # LIMIT

            # -------------------------------------------------



            sql = self._apply_limit(

                sql,

                parsed_intent

            )



            # -------------------------------------------------

            # VALIDATE

            # -------------------------------------------------



            sql = self.validator.validate(

                sql

            )



            logger.info(

                f"SQL generated: "

                f"{sql[:300]}"

            )



            return sql



        except Exception as e:



            logger.warning(

                f"SQL generation failed: {e}, "

                f"using template fallback"

            )



            sql = self._template_sql(

                parsed_intent,

                table_name,

                schema,

                dataset_id

            )



            return self.validator.validate(

                sql

            )



    # =====================================================

    # LIMIT

    # =====================================================



    def _apply_limit(self, sql: str, intent: dict) -> str:
        """Apply safe row limits without limiting scalar aggregate results."""
        sql = str(sql).strip().rstrip(";")

        has_aggregate = bool(
            re.search(
                r"\b(COUNT|SUM|AVG|MIN|MAX)\s*\(",
                sql,
                flags=re.IGNORECASE,
            )
        )
        has_group_by = bool(
            re.search(r"\bGROUP\s+BY\b", sql, flags=re.IGNORECASE)
        )

        # A scalar aggregate returns one row; LIMIT is unnecessary.
        if has_aggregate and not has_group_by:
            return re.sub(
                r"\s+LIMIT\s+\d+\s*$",
                "",
                sql,
                flags=re.IGNORECASE,
            )

        # Bound grouped and non-aggregate result sets.
        try:
            limit = max(1, min(int(intent.get("limit") or 10), 100))
        except (TypeError, ValueError):
            limit = 10

        if re.search(r"\bLIMIT\s+\d+\s*$", sql, flags=re.IGNORECASE):
            sql = re.sub(
                r"\bLIMIT\s+\d+\s*$",
                f"LIMIT {limit}",
                sql,
                flags=re.IGNORECASE,
            )
        else:
            sql += f"\nLIMIT {limit}"

        return sql


    def _template_sql(

        self,

        intent: dict,

        table: str,

        schema: dict,

        dataset_id: str

    ) -> str:



        intent_type = intent.get(

            "intent",

            "aggregate"

        )



        aggregation = str(

            intent.get(

                "aggregation",

                "sum"

            )

        ).lower()



        metric = intent.get(

            "metric"

        )



        dimensions = intent.get(

            "dimensions",

            []

        ) or []



        filters = intent.get(

            "filters",

            []

        ) or []



        # -------------------------------------------------

        # Resolve metric

        # -------------------------------------------------



        metric = self._resolve_metric(

            metric,

            schema

        )



        # -------------------------------------------------

        # COUNT

        # -------------------------------------------------



        if aggregation == "count":



            count_column = metric



            if (

                not count_column

                or count_column == "*"

            ):



                metric_sql = "COUNT(*)"



            else:



                metric_sql = (

                    "COUNT("

                    + self._quote_identifier(

                        count_column

                    )

                    + ")"

                )



            alias = "total_count"



        # -------------------------------------------------

        # OTHER AGGREGATES

        # -------------------------------------------------



        else:



            if not metric:



                metric_columns = schema.get(

                    "metric_columns",

                    []

                )



                if metric_columns:



                    metric = metric_columns[0]



                elif schema.get(

                    "revenue_column"

                ):



                    metric = schema[

                        "revenue_column"

                    ]



                else:



                    raise ValueError(

                        "No analytical metric "

                        "available for query."

                    )



            if aggregation in {"sum", "avg", "min", "max"} and not self._is_numeric_metric(
                dataset_id, metric, schema
            ):
                logger.info(
                    "Replacing %s on non-numeric metric %s with COUNT",
                    aggregation,
                    metric,
                )
                aggregation = "count"
                metric_sql = (
                    "COUNT(*)" if metric == "*"
                    else f"COUNT({self._quote_identifier(metric)})"
                )
                alias = "total_count"
            else:
                safe_metric = self._quote_identifier(metric)



                allowed = {
                    "sum": "SUM",
                    "avg": "AVG",
                    "min": "MIN",
                    "max": "MAX",
                    "count": "COUNT",
                }
                function = allowed.get(aggregation, "COUNT")
                metric_sql = f"{function}({safe_metric})"
                alias = f"{aggregation}_{str(metric).replace(' ', '_')}"



        # -------------------------------------------------

        # FILTER SQL

        # -------------------------------------------------



        where_sql = (

            self._build_filters(

                filters,

                schema,

                dataset_id

            )

        )



        # -------------------------------------------------

        # DIMENSION

        # -------------------------------------------------



        resolved_dimensions = []
        for value in dimensions:
            resolved = self._resolve_dimension(value, schema)
            if resolved and resolved != "*" and resolved not in resolved_dimensions:
                resolved_dimensions.append(resolved)
        dimension = resolved_dimensions[0] if resolved_dimensions else None



        # -------------------------------------------------

        # TREND

        # -------------------------------------------------



        if intent_type == "trend":
            date_column = schema.get("date_column")
            if not date_column:
                raise ValueError("Trend requested but no date column was detected.")

            date_sql = self._quote_identifier(date_column)
            granularity = str(intent.get("trend_granularity", "day")).lower()
            if granularity not in {"day", "week", "month", "quarter", "year"}:
                granularity = "day"
            date_text = f"CAST({date_sql} AS VARCHAR)"
            date_formats = (
                "%m/%d/%Y %I:%M:%S %p",
                "%-m/%-d/%Y %I:%M:%S %p",
                "%m/%d/%Y %H:%M:%S",
                "%-m/%-d/%Y %H:%M:%S",
                "%m/%d/%Y",
                "%-m/%-d/%Y",
                "%d/%m/%Y",
                "%-d/%-m/%Y",
                "%m-%d-%Y",
                "%-m-%-d-%Y",
                "%d-%m-%Y",
                "%-d-%-m-%Y",
                "%m/%d/%y",
                "%-m/%-d/%y",
                "%Y%m%d",
            )
            timestamp_expression = "COALESCE(\n        TRY_CAST("
            timestamp_expression += f"{date_sql} AS TIMESTAMP),\n"
            timestamp_expression += ",\n".join(
                f"        TRY_STRPTIME({date_text}, '{date_format}')"
                for date_format in date_formats
            )
            timestamp_expression += "\n    )"
            date_expression = (
                f"DATE_TRUNC('{granularity}', "
                f"{timestamp_expression})"
            )

            trend_dimensions = []
            for value in resolved_dimensions:
                if value != "*" and value != date_column and value not in trend_dimensions:
                    trend_dimensions.append(value)
            dimension_sql = [
                self._quote_identifier(value) for value in trend_dimensions
            ]
            select_sql = ",\n    ".join(
                [f"{date_expression} AS trend_period"] + dimension_sql
            )
            group_sql = ", ".join([date_expression] + dimension_sql)
            try:
                limit = max(1, min(int(intent.get("limit") or 100), 100))
            except (TypeError, ValueError):
                limit = 100

            return f"""
SELECT
    {select_sql},
    {metric_sql} AS {alias}
FROM {table}
{where_sql}
GROUP BY {group_sql}
ORDER BY {date_expression} ASC
LIMIT {limit}
""".strip()

        # -------------------------------------------------

        # AGGREGATE WITHOUT DIMENSION

        # -------------------------------------------------



        if (

            not dimension

            or dimension == "*"

        ):



            return f"""

SELECT

    {metric_sql} AS {alias}

FROM {table}

{where_sql}


""".strip()



        # -------------------------------------------------

        # DIMENSION QUERY

        # -------------------------------------------------



        dimension_sql = ", ".join(
            self._quote_identifier(value) for value in resolved_dimensions
        )



        limit = intent.get(

            "limit",

            10

        )



        if limit is None:

            limit = 100



        try:



            limit = max(

                1,

                min(

                    int(limit),

                    100

                )

            )



        except Exception:



            limit = 10



        direction = (

            intent.get(

                "order_by",

                {}

            )

            or {}

        ).get(

            "direction",

            "desc"

        ).upper()



        if direction not in {

            "ASC",

            "DESC"

        }:



            direction = "DESC"



        return f"""

SELECT

    {dimension_sql},

    {metric_sql} AS {alias}

FROM {table}

{where_sql}

GROUP BY {dimension_sql}

ORDER BY {alias} {direction}

LIMIT {limit}

""".strip()
