"""

DataLens AI — Semantic Query Enricher

\-------------------------------------

Deterministic semantic enrichment layered on top of the LLM parser.



Supports:

\- HR binary attrition-rate semantics

\- HR retention-risk analysis

\- Top/bottom attrition-rate comparisons

\- Dimension recovery from natural-language questions



The layer remains schema-driven and only activates when the meaning is

unambiguous. Normal queries continue through the existing LLM SQL path.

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



    RETENTION_WORDS = (

        "retention",

        "retention risk",

        "turnover",

        "employee risk",

        "retention risks",

        "requires the most attention",

        "most attention",

        "retention problem",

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



        attrition_column = cls._find_column(schema, preferred=("attrition",))



        is_retention = cls._is_retention_question(q, schema)

        asks_employee_attrition = (
            any(term in q for term in (
                "employee", "employees", "staff", "worker", "workers"
            ))
            and any(term in q for term in (
                "left", "leaving", "leave", "resigned",
                "resignation", "quit", "quitting", "turnover"
            ))
        )

        if not attrition_column or (
            "attrition" not in q
            and not is_retention
            and not asks_employee_attrition
        ):
            return result



        # ---------------------------------------------------------

        # HR RETENTION / RISK ANALYSIS

        # ---------------------------------------------------------

        # Broad questions such as:

        #   "Analyze the dataset for potential employee retention risks"

        # should not be converted into arbitrary multi-dimensional

        # SUM(attrition) queries. The deterministic semantic operation

        # asks for department-level business risk metrics instead.

        # ---------------------------------------------------------

        if is_retention:

            dimensions = cls._retention_dimensions(q, result, schema, attrition_column)



            result["semantic_operation"] = "hr_retention_analysis"

            result["metric"] = attrition_column

            result["aggregation"] = "rate"

            result["rate_column"] = attrition_column

            result["positive_value"] = "Yes"

            result["rate_label"] = "Attrition Rate"

            result["dimensions"] = dimensions

            result["intent"] = "compare"

            result["limit"] = 10

            result["order_by"] = {

                "field": "attrition_rate",

                "direction": "desc",

            }

            return result



        # ---------------------------------------------------------

        # HR: ATTRITION RATE

        # ---------------------------------------------------------

        if cls._contains_rate_word(q):

            result["metric"] = attrition_column

            result["aggregation"] = "rate"

            result["semantic_operation"] = "binary_rate"

            result["rate_column"] = attrition_column

            result["positive_value"] = "Yes"

            result["rate_label"] = "Attrition Rate"

            # Keep explicit filters, including Attrition filters, so semantic
            # enrichment does not silently change the requested population.

            # Reconstruct dimensions from the actual wording instead of

            # trusting arbitrary LLM-inferred dimensions. This prevents

            # queries such as "highest attrition rate by department" from

            # accidentally grouping by gender/marital status/job role too.

            mentioned_dimensions = cls._dimensions_mentioned_in_question(

                q,

                schema,

                exclude=(attrition_column,),

            )



            result["dimensions"] = mentioned_dimensions



            if cls._contains_any(q, cls.TOP_WORDS):

                result["intent"] = "top_n"

                result["order_by"] = {"field": "attrition_rate", "direction": "desc"}

            elif cls._contains_any(q, cls.BOTTOM_WORDS):

                result["intent"] = "bottom_n"

                result["order_by"] = {"field": "attrition_rate", "direction": "asc"}

            elif result.get("dimensions"):

                result["intent"] = "compare"

                result["order_by"] = {

                    "field": "attrition_rate",

                    "direction": "desc",

                }

            else:

                result["intent"] = "aggregate"

                result["order_by"] = None



        return result



    @classmethod

    def _is_retention_question(cls, q: str, schema: dict) -> bool:

        domain = re.sub(r"[^a-z0-9]+", "", str(schema.get("domain", "")).lower())

        if domain and domain not in {
            "hr", "humanresources", "humanresource", "peopleanalytics", "humancapital"
        }:

            return False



        if cls._contains_any(q, cls.RETENTION_WORDS):

            return True



        # Multi-metric HR comparison where the business question asks

        # which department needs attention.

        return (

            "employee count" in q

            and ("average income" in q or "monthly income" in q)

            and "department" in q

            and ("attention" in q or "risk" in q)

        )



    @classmethod

    def _retention_dimensions(cls, q: str, parsed: dict, schema: dict, rate_column=None):

        category_columns = schema.get("category_columns", []) or []
        candidates = cls._dimension_columns(schema)
        grouping = re.search(
            r"\b(?:by|across|per|for each|grouped by|broken down by)\b(.+)$",
            q,
        )
        eligible_columns = candidates if grouping else category_columns

        dimensions = []



        # Explicit dimensions in the question take priority.

        aliases = {

            "department": ("department",),

            "jobrole": ("job role", "jobrole", "role"),

            "overtime": ("overtime", "overtime status"),

            "gender": ("gender",),

            "maritalstatus": ("marital status", "maritalstatus"),

        }



        for column in eligible_columns:

            if rate_column and str(column).lower() == str(rate_column).lower():

                continue

            key = str(column).lower().replace("_", "")

            phrases = aliases.get(key, (str(column).lower().replace("_", " "),))

            if any(re.search(rf"\b{re.escape(phrase)}\b", q) for phrase in phrases):

                dimensions.append(column)



        # Use an explicitly parsed dimension only if it is meaningful.

        for dimension in parsed.get("dimensions", []) or []:

            if (

                dimension in eligible_columns

                and (not rate_column or str(dimension).lower() != str(rate_column).lower())

            ):

                if dimension not in dimensions:

                    dimensions.append(dimension)



        # Default broad retention analysis to department. This produces

        # a business-readable result instead of arbitrary LLM dimensions.

        department = schema.get("department_column")

        if not dimensions and department:

            dimensions = [department]



        # Keep broad comparisons manageable.

        return dimensions



    @staticmethod
    def _dimensions_mentioned_in_question(q: str, schema: dict, exclude=()):
        """Find explicitly requested categorical or numeric grouping columns."""
        dimensions = []
        excluded = {str(value).lower() for value in exclude}
        candidates = SemanticQueryEnricher._dimension_columns(schema)
        grouping = re.search(
            r"\b(?:by|across|per|for each|grouped by|broken down by)\b(.+)$",
            q,
        )
        search_text = grouping.group(1) if grouping else q

        aliases = {
            "jobrole": ("job role", "jobrole"),
            "maritalstatus": ("marital status", "maritalstatus"),
            "businesstravel": ("business travel", "businesstravel"),
            "agegroup": ("age group", "age band"),
        }
        for column in candidates:
            if str(column).lower() in excluded:
                continue
            normalized = str(column).lower().replace("_", " ").replace("-", " ")
            terms = aliases.get(
                re.sub(r"[^a-z0-9]", "", str(column).lower()),
                (normalized,),
            )
            if any(
                re.search(rf"\b{re.escape(term)}\b", search_text)
                for term in terms
            ):
                dimensions.append(column)
        return dimensions

    @staticmethod
    def _dimension_columns(schema: dict) -> list:
        """Collect available categorical and numeric columns for grouping."""
        columns = []
        for key in ("category_columns", "metric_columns"):
            values = schema.get(key, []) or []
            if isinstance(values, str):
                values = [values]
            for value in values:
                if isinstance(value, str) and value.strip() and not any(
                    str(existing).lower() == value.strip().lower()
                    for existing in columns
                ):
                    columns.append(value.strip())

        for key, value in schema.items():
            if key.endswith("_column") and isinstance(value, str) and value.strip():
                if not any(
                    str(existing).lower() == value.strip().lower()
                    for existing in columns
                ):
                    columns.append(value.strip())
        return columns


    @staticmethod

    def _dimension_from_question(q: str, schema: dict):

        category_columns = schema.get("category_columns", []) or []



        match = re.search(r"\bby\s+([a-zA-Z0-9_ -]+?)(?:\s+rate|\s*$)", q)

        if match:

            candidate = match.group(1).strip()

            for column in category_columns:

                readable = str(column).lower().replace("_", " ")

                if candidate == readable or candidate == str(column).lower():

                    return column



        for column in category_columns:

            readable = str(column).lower().replace("_", " ")

            if re.search(rf"\b{re.escape(readable)}\b", q):

                return column



        return None



    @staticmethod

    def _contains_rate_word(q: str) -> bool:

        return any(re.search(rf"\b{re.escape(word)}\b", q) for word in SemanticQueryEnricher.RATE_WORDS)



    @staticmethod

    def _contains_any(q: str, words) -> bool:

        return any(re.search(rf"\b{re.escape(word)}\b", q) for word in words)



    @staticmethod

    def _find_column(schema: dict, preferred=()):

        all_columns = []

        for key in ("metric_columns", "category_columns"):

            all_columns.extend(schema.get(key, []) or [])



        for key in (

            "date_column", "entity_column", "revenue_column", "profit_column",

            "product_column", "customer_column", "quantity_column", "patient_column",

            "diagnosis_column", "hospital_column", "department_column", "transaction_column",

            "account_column", "region_column",

        ):

            value = schema.get(key)

            if value:

                all_columns.append(value)



        for wanted in preferred:

            for column in all_columns:

                if str(column).lower() == wanted.lower():

                    return column

        return None
