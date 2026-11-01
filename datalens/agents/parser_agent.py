"""

Parser Agent — Stage 1



Converts natural language into structured query intent.



Supports:

\- Retail

\- Business

\- Healthcare

\- Finance

\- HR

\- Marketing

\- Logistics



Important:

\- LLM-selected valid metrics are preserved.

\- Schema aliases such as patient_column are resolved.

\- LLM filters are preserved.

\- Natural-language filters are added safely.

\- JSON / \`\`\`json / json-prefixed responses are supported.

"""



import json

import re



from utils.logger import setup_logger

from utils.llm_client import generate_response





logger = setup_logger(__name__)





class ParserAgent:



    def __init__(self):

        self.client = None



    # =========================================================

    # MAIN PARSER

    # =========================================================



    async def parse(

        self,

        question: str,

        schema: dict | None = None

    ) -> dict:



        schema = schema or {}



        question = str(

            question or ""

        ).strip()



        q = question.lower()



        # -----------------------------------------------------

        # SCHEMA QUESTION

        # -----------------------------------------------------



        if self._is_schema_question(q):



            result = {

                "intent": "schema_question",

                "metric": None,

                "dimensions": [],

                "filters": [],

                "limit": None,

                "aggregation": None,

                "order_by": None

            }



            logger.info(

                f"Schema question detected: {result}"

            )



            return result



        # -----------------------------------------------------

        # LLM PARSER

        # -----------------------------------------------------



        prompt = self._build_prompt(

            question,

            schema

        )



        try:



            response = generate_response(

                prompt

            )



            logger.info(

                "LLM parser raw response: "

                f"{str(response)[:1000]}"

            )



            parsed = self._extract_json(

                response

            )



            parsed = self._normalize(

                parsed,

                question,

                schema

            )



            logger.info(

                f"Parsed intent: {parsed}"

            )



            return parsed



        except Exception as e:



            logger.warning(

                f"Parser failed: {e}"

            )



            logger.warning(

                "Using schema-aware fallback parser"

            )



            return self._fallback_parse(

                question,

                schema

            )



    # =========================================================

    # PROMPT

    # =========================================================



    @staticmethod

    def _build_prompt(

        question: str,

        schema: dict

    ) -> str:



        return f"""

You are an expert analytics query parser.



Convert the user's question into structured JSON.



Dataset semantic schema:

{json.dumps(schema, default=str, indent=2)}



User question:

{question}



Allowed intents:

\- aggregate

\- count

\- top_n

\- bottom_n

\- trend

\- distribution

\- compare

\- schema_question



Required JSON:



{{

    "intent": "aggregate",

    "metric": "column_name",

    "dimensions": [],

    "filters": [],

    "limit": 10,

    "aggregation": "sum",

    "order_by": null

}}



Rules:



1\. Use actual dataset columns or exact semantic schema aliases.



2\. Never invent column names.



3\. If the user asks "how many patients":

   metric = patient_column

   aggregation = count

   intent = count



4\. If the user asks "how many rows":

   metric = *

   aggregation = count



5\. IDs should normally be counted, not summed.



6\. Numeric measures can use:

   sum

   avg

   min

   max

   count



7\. Category columns should be dimensions.



8\. Date columns should be dimensions for trend queries.



9\. Top questions should use top_n.



10\. Bottom questions should use bottom_n.



11\. "average hospital stay" means stay.



12\. "average age" means age.



13\. "average admission deposit" means admission_deposit

    or the schema's revenue_column.



14\. "patients by department":

    metric = patient_column

    aggregation = count

    dimensions = ["department"]



15\. "patients by admission type":

    metric = patient_column

    aggregation = count

    dimensions = ["type_of_admission"]



16\. "patients by severity":

    metric = patient_column

    aggregation = count

    dimensions = ["severity_of_illness"]



17\. "patients by hospital type":

    metric = patient_column

    aggregation = count

    dimensions = ["hospital_type_code"]



18\. "patients in each hospital type":

    metric = patient_column

    aggregation = count

    dimensions = ["hospital_type_code"]



19\. "hospital type" is different from "hospital".



20\. If the user asks for "hospital type", use hospital_type_code

    or the matching hospital type category column.



21\. If the user asks for "hospital", use hospital_column.



22\. Never replace "hospital type" with "hospital".



23\. Only include dimensions explicitly requested or clearly implied

    by the question.



24\. Do not add extra dimensions merely because one word overlaps

    with another dimension.



25\. PRESERVE ALL FILTERS.



26\. For example:

    "patients with severe illness"



    must contain:



    {{

        "column": "severity_of_illness",

        "operator": "=",

        "value": "severe"

    }}



27\. "emergency admissions" must preserve:

    type_of_admission = emergency



28\. Do not remove filters during normalization.



29\. Return JSON only.



30\. Do not return markdown.



31\. Do not return explanations.

"""



    # =========================================================

    # JSON EXTRACTION

    # =========================================================



    @staticmethod

    def _extract_json(

        response: str

    ) -> dict:



        if response is None:



            raise ValueError(

                "LLM returned None"

            )



        text = str(

            response

        ).strip()



        if not text:



            raise ValueError(

                "LLM returned empty response"

            )



        # -----------------------------------------------------

        # Remove markdown fences

        # -----------------------------------------------------



        text = re.sub(

            r"\`\`\`(?:json|JSON|Json)?",

            "",

            text

        )



        text = text.replace(

            "\`\`\`",

            ""

        ).strip()



        # -----------------------------------------------------

        # Handle:

        #

        # json

        # {

        # ...

        # }

        # -----------------------------------------------------



        if text.lower().startswith("json"):



            text = text[

                4:

            ].strip()



        # -----------------------------------------------------

        # Direct JSON

        # -----------------------------------------------------



        try:



            parsed = json.loads(

                text

            )



            if isinstance(

                parsed,

                dict

            ):



                return parsed



        except json.JSONDecodeError:



            pass



        # -----------------------------------------------------

        # Find JSON object inside text

        # -----------------------------------------------------



        start = text.find(

            "{"

        )



        if start == -1:



            raise ValueError(

                "No JSON object found"

            )



        depth = 0

        in_string = False

        escaped = False

        end = -1



        for i in range(

            start,

            len(text)

        ):



            char = text[i]



            if escaped:



                escaped = False



                continue



            if (

                char == "\\\\"

                and in_string

            ):



                escaped = True



                continue



            if char == '"':



                in_string = not in_string



                continue



            if in_string:



                continue



            if char == "{":



                depth += 1



            elif char == "}":



                depth -= 1



                if depth == 0:



                    end = i



                    break



        if end == -1:



            end = text.rfind(

                "}"

            )



        if end <= start:



            raise ValueError(

                "Invalid JSON object"

            )



        json_text = text[

            start:end + 1

        ]



        try:



            parsed = json.loads(

                json_text

            )



        except json.JSONDecodeError as e:



            raise ValueError(

                f"Invalid JSON returned by LLM: {e}"

            )



        if not isinstance(

            parsed,

            dict

        ):



            raise ValueError(

                "LLM JSON is not an object"

            )



        return parsed



    # =========================================================

    # SCHEMA QUESTION

    # =========================================================



    @staticmethod

    def _is_schema_question(

        q: str

    ) -> bool:



        patterns = [

            "what columns",

            "which columns",

            "list columns",

            "show columns",

            "column names",

            "dataset columns",

            "dataset schema",

            "what is the schema",

            "show schema",

            "describe the dataset",

            "describe dataset",

            "dataset structure",

            "what data is available",

            "what fields",

            "which fields",

        ]



        return any(

            pattern in q

            for pattern in patterns

        )



    # =========================================================

    # NORMALIZATION

    # =========================================================



    def _normalize(

        self,

        parsed: dict,

        question: str,

        schema: dict

    ) -> dict:



        q = question.lower()



        parsed = dict(

            parsed or {}

        )



        # -----------------------------------------------------

        # DEFAULT STRUCTURE

        # -----------------------------------------------------



        parsed.setdefault(

            "intent",

            "aggregate"

        )



        parsed.setdefault(

            "metric",

            None

        )



        parsed.setdefault(

            "dimensions",

            []

        )



        parsed.setdefault(

            "filters",

            []

        )



        parsed.setdefault(

            "limit",

            10

        )



        parsed.setdefault(

            "aggregation",

            "sum"

        )



        parsed.setdefault(

            "order_by",

            None

        )



        # -----------------------------------------------------

        # BASIC NORMALIZATION

        # -----------------------------------------------------



        parsed["intent"] = str(

            parsed["intent"] or "aggregate"

        ).lower().strip()



        parsed["aggregation"] = (

            self._normalize_aggregation(

                parsed["aggregation"]

            )

        )



        parsed["dimensions"] = (

            self._normalize_list(

                parsed["dimensions"]

            )

        )



        parsed["limit"] = (

            self._normalize_limit(

                parsed["limit"]

            )

        )



        # -----------------------------------------------------

        # RESOLVE LLM METRIC FIRST

        # -----------------------------------------------------



        parsed["metric"] = (

            self._resolve_column(

                parsed.get("metric"),

                schema

            )

        )



        # -----------------------------------------------------

        # RESOLVE DIMENSIONS

        # -----------------------------------------------------



        resolved_dimensions = []



        for dimension in parsed[

            "dimensions"

        ]:



            resolved = (

                self._resolve_column(

                    dimension,

                    schema

                )

            )



            if resolved:



                if resolved not in resolved_dimensions:



                    resolved_dimensions.append(

                        resolved

                    )



        parsed["dimensions"] = (

            resolved_dimensions

        )



        # -----------------------------------------------------

        # NORMALIZE LLM FILTERS

        # -----------------------------------------------------



        parsed["filters"] = (

            self._normalize_filters(

                parsed.get("filters"),

                schema

            )

        )



        # =====================================================

        # SCHEMA QUESTION

        # =====================================================



        if self._is_schema_question(q):



            parsed["intent"] = (

                "schema_question"

            )



            parsed["metric"] = None

            parsed["dimensions"] = []

            parsed["filters"] = []

            parsed["aggregation"] = None

            parsed["order_by"] = None



            return parsed



        # =====================================================

        # COUNT

        # =====================================================



        if self._is_count_question(q):



            parsed["aggregation"] = (

                "count"

            )



            if (

                "patient" in q

                and schema.get(

                    "patient_column"

                )

            ):



                parsed["metric"] = (

                    schema[

                        "patient_column"

                    ]

                )



            elif (

                "customer" in q

                and schema.get(

                    "customer_column"

                )

            ):



                parsed["metric"] = (

                    schema[

                        "customer_column"

                    ]

                )



            elif (

                "product" in q

                and schema.get(

                    "product_column"

                )

            ):



                parsed["metric"] = (

                    schema[

                        "product_column"

                    ]

                )



            elif (

                "row" in q

                or "rows" in q

                or "record" in q

                or "records" in q

            ):



                parsed["metric"] = "*"



            elif not self._is_valid_column(

                parsed["metric"],

                schema

            ):



                parsed["metric"] = (

                    schema.get(

                        "entity_column"

                    )

                    or "*"

                )



        # =====================================================

        # METRIC FALLBACK

        # =====================================================



        if not self._is_valid_column(

            parsed["metric"],

            schema

        ):



            metric = (

                self._metric_from_question(

                    q,

                    schema

                )

            )



            if metric:



                parsed["metric"] = metric



        # =====================================================

        # AGGREGATION FROM QUESTION

        # =====================================================



        question_aggregation = (

            self._aggregation_from_question(

                q

            )

        )



        if question_aggregation:



            parsed["aggregation"] = (

                question_aggregation

            )



        # =====================================================

        # DIMENSION DETECTION

        # =====================================================



        detected_dimension = (

            self._dimension_from_question(

                q,

                schema

            )

        )



        if (

            detected_dimension

            and detected_dimension

            not in parsed["dimensions"]

        ):



            parsed["dimensions"].append(

                detected_dimension

            )



        # =====================================================

        # FILTER DETECTION

        # =====================================================



        detected_filters = (

            self._extract_question_filters(

                q,

                schema

            )

        )



        parsed["filters"] = (

            self._merge_filters(

                parsed["filters"],

                detected_filters,

                schema

            )

        )



        # =====================================================

        # TOP / BOTTOM

        # =====================================================



        if self._has_any(

            q,

            [

                "top",

                "best",

                "highest",

                "largest",

                "most"

            ]

        ):



            parsed["intent"] = (

                "top_n"

            )



            parsed["order_by"] = {

                "field": self._aggregation_alias(

                    parsed["metric"],

                    parsed["aggregation"]

                ),

                "direction": "desc"

            }



        elif self._has_any(

            q,

            [

                "bottom",

                "worst",

                "lowest",

                "least"

            ]

        ):



            parsed["intent"] = (

                "bottom_n"

            )



            parsed["order_by"] = {

                "field": self._aggregation_alias(

                    parsed["metric"],

                    parsed["aggregation"]

                ),

                "direction": "asc"

            }



        # =====================================================

        # TREND

        # =====================================================



        if self._has_any(

            q,

            [

                "trend",

                "over time",

                "monthly",

                "daily",

                "yearly",

                "weekly",

                "growth"

            ]

        ):



            parsed["intent"] = (

                "trend"

            )



            date_column = (

                schema.get(

                    "date_column"

                )

            )



            if (

                date_column

                and date_column

                not in parsed["dimensions"]

            ):



                parsed["dimensions"].append(

                    date_column

                )



        # =====================================================

        # DISTRIBUTION

        # =====================================================



        if self._has_any(

            q,

            [

                "distribution",

                "share",

                "percentage",

                "breakdown"

            ]

        ):



            parsed["intent"] = (

                "distribution"

            )



        # =====================================================

        # COMPARE

        # =====================================================



        if (

            "compare" in q

            or "comparison" in q

            or "versus" in q

            or " vs " in q

        ):



            parsed["intent"] = (

                "compare"

            )



        # =====================================================

        # COUNT + DIMENSION

        # =====================================================



        if (

            parsed["aggregation"]

            == "count"

            and parsed["dimensions"]

        ):



            if parsed["intent"] == "count":



                parsed["intent"] = (

                    "aggregate"

                )



        # =====================================================

        # FINAL VALIDATION

        # =====================================================



        parsed["dimensions"] = [

            dimension

            for dimension

            in parsed["dimensions"]

            if self._is_valid_column(

                dimension,

                schema

            )

        ]



        parsed["filters"] = (

            self._normalize_filters(

                parsed["filters"],

                schema

            )

        )



        logger.info(

            f"Normalized intent: {parsed}"

        )



        return parsed



    # =========================================================

    # COLUMN RESOLUTION

    # =========================================================



    @staticmethod
    def _canonical_column_name(value) -> str:
        """Create a comparable representation of a column reference."""
        if value is None:
            return ""
        return re.sub(r"[^a-z0-9]+", "", str(value).strip().lower())

    @staticmethod
    def _strip_aggregation_words(value) -> str:
        """
        Remove aggregation words from an LLM-generated metric name.

        Handles names such as:
            average_monthly_income
            avg_monthly_income
            mean_monthly_income
            total_sales
            sum_revenue
            maximum_profit
            minimum_income

        Separators such as underscores, spaces and hyphens are treated
        consistently so aggregation words are removed correctly.
        """
        if value is None:
            return ""

        value = str(value).strip().lower()

        # Normalize separators first. This is important because regex word
        # boundaries treat '_' as a word character.
        normalized = re.sub(r"[_\-\s]+", " ", value)

        aggregation_words = {
            "average", "avg", "mean", "total", "sum",
            "maximum", "max", "minimum", "min",
            "count", "number"
        }

        tokens = normalized.split()
        tokens = [
            token for token in tokens
            if token not in aggregation_words
        ]

        return " ".join(tokens).strip()

    @staticmethod
    def _resolve_column(value, schema: dict):
        """
        Resolve an LLM-generated column reference against the actual schema.

        Resolution order:
            1. Exact match
            2. Canonical match
            3. Aggregation-word removal
            4. Canonical match after aggregation removal
            5. Schema semantic aliases
            6. Conservative token matching
            7. Safe containment fallback

        This is domain-agnostic and uses only the supplied schema.
        """
        if value is None:
            return None

        value = str(value).strip()

        if not value:
            return None

        if value == "*":
            return "*"

        all_columns = ParserAgent._all_schema_columns(schema)

        if not all_columns:
            logger.warning(
                "Column resolver received an empty schema column list. "
                f"Requested column: {value}"
            )
            return None

        value_lower = value.lower()

        # ---------------------------------------------------------
        # 1. EXACT MATCH
        # ---------------------------------------------------------
        for column in all_columns:
            if str(column).strip().lower() == value_lower:
                return column

        # ---------------------------------------------------------
        # 2. CANONICAL MATCH
        # monthly_income == Monthly Income == monthlyincome
        # ---------------------------------------------------------
        canonical_value = ParserAgent._canonical_column_name(value)

        if canonical_value:
            for column in all_columns:
                if (
                    canonical_value
                    == ParserAgent._canonical_column_name(column)
                ):
                    return column

        # ---------------------------------------------------------
        # 3. REMOVE AGGREGATION WORDS
        # average_monthly_income -> monthly income
        # ---------------------------------------------------------
        stripped = ParserAgent._strip_aggregation_words(value)
        stripped_canonical = ParserAgent._canonical_column_name(stripped)

        if stripped_canonical:
            for column in all_columns:
                if (
                    stripped_canonical
                    == ParserAgent._canonical_column_name(column)
                ):
                    return column

        # ---------------------------------------------------------
        # 4. SEMANTIC ALIASES
        # ---------------------------------------------------------
        aliases = {
            "patient_column": "patient_column",
            "patient": "patient_column",
            "patients": "patient_column",
            "patient_id": "patient_column",
            "patientid": "patient_column",

            "customer_column": "customer_column",
            "customer": "customer_column",
            "customers": "customer_column",
            "customer_id": "customer_column",
            "customerid": "customer_column",

            "product_column": "product_column",
            "product": "product_column",
            "products": "product_column",
            "product_id": "product_column",
            "productid": "product_column",

            "revenue_column": "revenue_column",
            "revenue": "revenue_column",
            "sales": "revenue_column",
            "turnover": "revenue_column",

            "profit_column": "profit_column",
            "profit": "profit_column",

            "quantity_column": "quantity_column",
            "quantity": "quantity_column",
            "units": "quantity_column",
            "volume": "quantity_column",

            "department_column": "department_column",
            "department": "department_column",
            "departments": "department_column",

            "hospital_column": "hospital_column",
            "hospital": "hospital_column",
            "hospitals": "hospital_column",

            "diagnosis_column": "diagnosis_column",
            "diagnosis": "diagnosis_column",
            "diagnoses": "diagnosis_column",

            "region_column": "region_column",
            "region": "region_column",
            "regions": "region_column",

            "date_column": "date_column",
            "date": "date_column",
            "dates": "date_column",

            "transaction_column": "transaction_column",
            "transaction": "transaction_column",
            "transactions": "transaction_column",

            "account_column": "account_column",
            "account": "account_column",
            "accounts": "account_column",
        }

        schema_key = aliases.get(value_lower)

        if schema_key:
            resolved = schema.get(schema_key)
            if resolved:
                return resolved

        # ---------------------------------------------------------
        # 5. CANONICAL ALIAS MATCH
        # ---------------------------------------------------------
        for alias, schema_key in aliases.items():
            if (
                ParserAgent._canonical_column_name(alias)
                == canonical_value
            ):
                resolved = schema.get(schema_key)
                if resolved:
                    return resolved

        # ---------------------------------------------------------
        # 6. CONSERVATIVE TOKEN MATCH
        # ---------------------------------------------------------
        stripped_text = ParserAgent._strip_aggregation_words(value)

        requested_tokens = re.findall(
            r"[a-z0-9]+",
            stripped_text.lower()
        )

        if requested_tokens:
            candidates = []

            for column in all_columns:
                column_text = str(column).lower()
                column_canonical = (
                    ParserAgent._canonical_column_name(column)
                )

                matched = True

                for token in requested_tokens:
                    token_canonical = (
                        ParserAgent._canonical_column_name(token)
                    )

                    if not token_canonical:
                        continue

                    if (
                        token_canonical not in column_canonical
                        and token not in column_text
                    ):
                        matched = False
                        break

                if matched:
                    candidates.append(column)

            if len(candidates) == 1:
                return candidates[0]

        # ---------------------------------------------------------
        # 7. SAFE COMPOSITION / CONTAINMENT FALLBACK
        # ---------------------------------------------------------
        if stripped_canonical:
            containment_candidates = []

            for column in all_columns:
                column_canonical = (
                    ParserAgent._canonical_column_name(column)
                )

                if (
                    stripped_canonical in column_canonical
                    or column_canonical in stripped_canonical
                ):
                    containment_candidates.append(column)

            if len(containment_candidates) == 1:
                return containment_candidates[0]

        logger.warning(
            f"Unable to resolve column '{value}' "
            f"against schema columns: {all_columns}"
        )

        return None

    # =========================================================

    # ALL SCHEMA COLUMNS

    # =========================================================

    @staticmethod
    def _all_schema_columns(schema: dict) -> list:
        """
        Return actual dataset columns exposed by Schema Agent.

        Supports the current DataLens schema structure while also accepting
        common generic/nested schema representations.
        """
        columns = []

        def add(value):
            if value is None:
                return

            if isinstance(value, str):
                value = value.strip()
                if value and value not in columns:
                    columns.append(value)

            elif isinstance(value, (list, tuple, set)):
                for item in value:
                    add(item)

            elif isinstance(value, dict):
                for key in (
                    "name",
                    "column",
                    "field",
                    "field_name"
                ):
                    if isinstance(value.get(key), str):
                        add(value[key])
                        return

        # ---------------------------------------------------------
        # PRIMARY SCHEMA COLLECTIONS
        # ---------------------------------------------------------
        for key in [
            "metric_columns",
            "category_columns",
            "identifier_columns",
            "numeric_columns",
            "categorical_columns",
            "columns",
            "column_names",
            "features",
            "fields",
            "date_columns",
            "measures",
            "metrics",
            "dimensions",
        ]:
            add(schema.get(key))

        # ---------------------------------------------------------
        # SPECIAL SCHEMA REFERENCES
        # ---------------------------------------------------------
        for key in [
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
        ]:
            add(schema.get(key))

        # ---------------------------------------------------------
        # NESTED SCHEMA SUPPORT
        # ---------------------------------------------------------
        for container_key in (
            "schema",
            "dataset_schema",
            "data_schema"
        ):
            nested = schema.get(container_key)

            if not isinstance(nested, dict):
                continue

            for key in [
                "metric_columns",
                "category_columns",
                "identifier_columns",
                "numeric_columns",
                "categorical_columns",
                "columns",
                "column_names",
                "features",
                "fields",
                "date_columns",
                "measures",
                "metrics",
                "dimensions",
            ]:
                add(nested.get(key))

        return columns

    # =========================================================

    # VALID COLUMN

    # =========================================================


    # =========================================================



    @staticmethod

    def _is_valid_column(

        value,

        schema: dict

    ) -> bool:



        if value == "*":

            return True



        if value is None:

            return False



        return any(

            str(value).lower()

            == str(column).lower()

            for column

            in ParserAgent._all_schema_columns(

                schema

            )

        )



    # =========================================================

    # METRIC FROM QUESTION

    # =========================================================



    def _metric_from_question(

        self,

        q: str,

        schema: dict

    ):



        # -----------------------------------------------------

        # PATIENT COUNT

        # -----------------------------------------------------



        if self._is_count_question(q):



            if (

                "patient" in q

                and schema.get(

                    "patient_column"

                )

            ):



                return schema[

                    "patient_column"

                ]



            if (

                "customer" in q

                and schema.get(

                    "customer_column"

                )

            ):



                return schema[

                    "customer_column"

                ]



            if (

                "product" in q

                and schema.get(

                    "product_column"

                )

            ):



                return schema[

                    "product_column"

                ]



            if (

                "row" in q

                or "record" in q

            ):



                return "*"



            return (

                schema.get(

                    "entity_column"

                )

                or "*"

            )



        # -----------------------------------------------------

        # STAY

        # -----------------------------------------------------



        if self._has_any(

            q,

            [

                "length of stay",

                "hospital stay",

                "length of hospitalization",

                "average stay",

                "avg stay"

            ]

        ):



            return self._find_metric(

                schema.get(

                    "metric_columns",

                    []

                ),

                [

                    "stay",

                    "length",

                    "los"

                ]

            )



        # -----------------------------------------------------

        # AGE

        # -----------------------------------------------------



        if (

            re.search(

                r"\bage\b",

                q

            )

            or "average age" in q

            or "avg age" in q

        ):



            return self._find_metric(

                schema.get(

                    "metric_columns",

                    []

                ),

                [

                    "age"

                ]

            )



        # -----------------------------------------------------

        # ADMISSION DEPOSIT

        # -----------------------------------------------------



        if self._has_any(

            q,

            [

                "admission deposit",

                "admission cost",

                "hospital cost",

                "deposit"

            ]

        ):



            return (

                schema.get(

                    "revenue_column"

                )

                or self._find_metric(

                    schema.get(

                        "metric_columns",

                        []

                    ),

                    [

                        "admission_deposit",

                        "deposit"

                    ]

                )

            )



        # -----------------------------------------------------

        # PROFIT

        # -----------------------------------------------------



        if (

            "profit" in q

            and schema.get(

                "profit_column"

            )

        ):



            return schema[

                "profit_column"

            ]



        # -----------------------------------------------------

        # REVENUE / SALES

        # -----------------------------------------------------



        if (

            (

                "revenue" in q

                or "sales" in q

            )

            and schema.get(

                "revenue_column"

            )

        ):



            return schema[

                "revenue_column"

            ]



        # -----------------------------------------------------

        # QUANTITY

        # -----------------------------------------------------



        if (

            (

                "quantity" in q

                or "units" in q

            )

            and schema.get(

                "quantity_column"

            )

        ):



            return schema[

                "quantity_column"

            ]



        # -----------------------------------------------------

        # EXACT COLUMN NAME

        # -----------------------------------------------------



        for column in (

            self._all_schema_columns(

                schema

            )

        ):



            readable = (

                str(column)

                .lower()

                .replace(

                    "_",

                    " "

                )

            )



            if readable in q:



                return column



        return None



    # =========================================================

    # DIMENSION FROM QUESTION

    # =========================================================



    def _dimension_from_question(

        self,

        q: str,

        schema: dict

    ):



        # =====================================================

        # HOSPITAL TYPE

        # IMPORTANT:

        # Must be checked BEFORE generic "hospital".

        # =====================================================



        hospital_type_column = self._find_metric(

            schema.get(

                "category_columns",

                []

            ),

            [

                "hospital_type_code",

                "hospital_type",

                "type_of_hospital"

            ]

        )



        if (

            hospital_type_column

            and (

                "hospital type" in q

                or "hospital types" in q

                or "type of hospital" in q

                or "types of hospital" in q

            )

        ):



            return hospital_type_column



        # =====================================================

        # DEPARTMENT

        # =====================================================



        if (

            "department" in q

            and schema.get(

                "department_column"

            )

        ):



            return schema[

                "department_column"

            ]



        # =====================================================

        # ADMISSION TYPE

        # =====================================================



        if self._has_any(

            q,

            [

                "admission type",

                "type of admission",

                "admission types"

            ]

        ):



            return self._find_metric(

                schema.get(

                    "category_columns",

                    []

                ),

                [

                    "type_of_admission",

                    "admission_type"

                ]

            )



        # =====================================================

        # SEVERITY

        # =====================================================



        if self._has_any(

            q,

            [

                "severity",

                "severity of illness"

            ]

        ):



            return self._find_metric(

                schema.get(

                    "category_columns",

                    []

                ),

                [

                    "severity_of_illness",

                    "severity"

                ]

            )



        # =====================================================

        # WARD

        # =====================================================



        if "ward" in q:



            return self._find_metric(

                schema.get(

                    "category_columns",

                    []

                ),

                [

                    "ward_type",

                    "ward_facility_code",

                    "ward"

                ]

            )



        # =====================================================

        # DIAGNOSIS

        # =====================================================



        if (

            "diagnosis" in q

            and schema.get(

                "diagnosis_column"

            )

        ):



            return schema[

                "diagnosis_column"

            ]



        # =====================================================

        # REGION

        # =====================================================



        if (

            "region" in q

            and schema.get(

                "region_column"

            )

        ):



            return schema[

                "region_column"

            ]



        # =====================================================

        # HOSPITAL

        # IMPORTANT:

        # Do NOT trigger for:

        # - hospital type

        # - type of hospital

        # - hospital stay

        # - length of stay

        # =====================================================



        if (

            "hospital" in q

            and schema.get(

                "hospital_column"

            )

            and "hospital type" not in q

            and "type of hospital" not in q

            and "hospital stay" not in q

            and "length of stay" not in q

        ):



            return schema[

                "hospital_column"

            ]



        # =====================================================

        # CUSTOMER

        # =====================================================



        if (

            "customer" in q

            and schema.get(

                "customer_column"

            )

        ):



            return schema[

                "customer_column"

            ]



        # =====================================================

        # PRODUCT

        # =====================================================



        if (

            "product" in q

            and schema.get(

                "product_column"

            )

        ):



            return schema[

                "product_column"

            ]



        return None



    # =========================================================

    # FILTER EXTRACTION

    # =========================================================



    def _extract_question_filters(

        self,

        q: str,

        schema: dict

    ) -> list:



        filters = []



        # -----------------------------------------------------

        # SEVERITY

        # -----------------------------------------------------



        severity_column = (

            self._find_metric(

                schema.get(

                    "category_columns",

                    []

                ),

                [

                    "severity_of_illness",

                    "severity"

                ]

            )

        )



        if severity_column:



            for value in [

                "minor",

                "moderate",

                "severe"

            ]:



                if re.search(

                    rf"\b{value}\b",

                    q

                ):



                    filters.append({

                        "column":

                            severity_column,

                        "operator":

                            "=",

                        "value":

                            value

                    })



                    break



        # -----------------------------------------------------

        # ADMISSION TYPE

        # -----------------------------------------------------



        admission_column = (

            self._find_metric(

                schema.get(

                    "category_columns",

                    []

                ),

                [

                    "type_of_admission",

                    "admission_type"

                ]

            )

        )



        if admission_column:



            for value in [

                "emergency",

                "trauma",

                "urgent",

                "elective"

            ]:



                if re.search(

                    rf"\b{value}\b",

                    q

                ):



                    filters.append({

                        "column":

                            admission_column,

                        "operator":

                            "=",

                        "value":

                            value

                    })



                    break



        # -----------------------------------------------------

        # EXPLICIT FILTER

        #

        # Example:

        # department = gynecology

        # severity is severe

        # -----------------------------------------------------



        for column in (

            self._all_schema_columns(

                schema

            )

        ):



            column_name = str(

                column

            )



            readable = (

                column_name

                .replace(

                    "_",

                    " "

                )

            )



            pattern = (

                rf"(?:"

                rf"{re.escape(readable)}"

                rf"|"

                rf"{re.escape(column_name)}"

                rf")"

                rf"\s*(?:=|is|equals|equal to)\s*"

                rf"([a-zA-Z0-9_.-]+)"

            )



            match = re.search(

                pattern,

                q

            )



            if match:



                filters.append({

                    "column":

                        column,

                    "operator":

                        "=",

                    "value":

                        match.group(1)

                })



        return filters



    # =========================================================

    # FILTER NORMALIZATION

    # =========================================================



    def _normalize_filters(

        self,

        filters,

        schema: dict

    ) -> list:



        if not isinstance(

            filters,

            list

        ):



            return []



        result = []



        allowed = {

            "=",

            "==",

            "!=",

            "<>",

            ">",

            ">=",

            "<",

            "<=",

            "in",

            "not in"

        }



        for item in filters:



            if not isinstance(

                item,

                dict

            ):



                continue



            raw_column = (

                item.get("column")

                or item.get("field")

            )



            column = (

                self._resolve_column(

                    raw_column,

                    schema

                )

            )



            if not column:

                continue



            operator = str(

                item.get(

                    "operator",

                    "="

                )

            ).lower().strip()



            if operator not in allowed:



                operator = "="



            if operator == "==":



                operator = "="



            value = item.get(

                "value"

            )



            if value is None:

                continue



            result.append({

                "column":

                    column,

                "operator":

                    operator,

                "value":

                    value

            })



        return result



    # =========================================================

    # MERGE FILTERS

    # =========================================================



    def _merge_filters(

        self,

        existing: list,

        detected: list,

        schema: dict

    ) -> list:



        merged = (

            self._normalize_filters(

                existing,

                schema

            )

        )



        detected = (

            self._normalize_filters(

                detected,

                schema

            )

        )



        for new_filter in detected:



            exists = any(

                (

                    current["column"]

                    == new_filter["column"]

                    and

                    current["operator"]

                    == new_filter["operator"]

                    and

                    str(

                        current["value"]

                    ).lower()

                    ==

                    str(

                        new_filter["value"]

                    ).lower()

                )

                for current in merged

            )



            if not exists:



                merged.append(

                    new_filter

                )



        return merged



    # =========================================================

    # AGGREGATION

    # =========================================================



    @staticmethod

    def _aggregation_from_question(

        q: str

    ):



        if (

            "how many" in q

            or "number of" in q

            or "count of" in q

        ):



            return "count"



        if re.search(

            r"\baverage\b|\bavg\b|\bmean\b",

            q

        ):



            return "avg"



        if re.search(

            r"\bminimum\b|\bmin\b",

            q

        ):



            return "min"



        if re.search(

            r"\bmaximum\b|\bmax\b",

            q

        ):



            return "max"



        if (

            "total" in q

            or "sum" in q

        ):



            return "sum"



        return None



    # =========================================================

    # NORMALIZE AGGREGATION

    # =========================================================



    @staticmethod

    def _normalize_aggregation(

        value

    ):



        if value is None:

            return "sum"



        value = str(

            value

        ).lower().strip()



        mapping = {

            "average": "avg",

            "mean": "avg",

            "maximum": "max",

            "minimum": "min",

            "total": "sum"

        }



        return mapping.get(

            value,

            value

        )



    # =========================================================

    # COUNT DETECTION

    # =========================================================



    @staticmethod

    def _is_count_question(

        q: str

    ) -> bool:



        return (

            "how many" in q

            or "number of" in q

            or "count of" in q

            or re.search(

                r"\bcount\b",

                q

            ) is not None

            or "total patients" in q

            or "total patient" in q

        )



    # =========================================================

    # FALLBACK PARSER

    # =========================================================



    def _fallback_parse(

        self,

        question: str,

        schema: dict

    ) -> dict:



        q = question.lower().strip()



        metric = (

            self._metric_from_question(

                q,

                schema

            )

        )



        if metric is None:



            metric = (

                schema.get(

                    "revenue_column"

                )

                or (

                    schema.get(

                        "metric_columns"

                    )

                    or [None]

                )[0]

            )



        aggregation = (

            self._aggregation_from_question(

                q

            )

            or "sum"

        )



        dimensions = []



        dimension = (

            self._dimension_from_question(

                q,

                schema

            )

        )



        if dimension:



            dimensions.append(

                dimension

            )



        filters = (

            self._extract_question_filters(

                q,

                schema

            )

        )



        # -----------------------------------------------------

        # TOP

        # -----------------------------------------------------



        if self._has_any(

            q,

            [

                "top",

                "best",

                "highest",

                "largest",

                "most"

            ]

        ):



            intent = "top_n"



            order_by = {

                "field":

                    self._aggregation_alias(

                        metric,

                        aggregation

                    ),

                "direction":

                    "desc"

            }



        # -----------------------------------------------------

        # BOTTOM

        # -----------------------------------------------------



        elif self._has_any(

            q,

            [

                "bottom",

                "worst",

                "lowest",

                "least"

            ]

        ):



            intent = "bottom_n"



            order_by = {

                "field":

                    self._aggregation_alias(

                        metric,

                        aggregation

                    ),

                "direction":

                    "asc"

            }



        # -----------------------------------------------------

        # TREND

        # -----------------------------------------------------



        elif self._has_any(

            q,

            [

                "trend",

                "over time",

                "monthly",

                "daily",

                "yearly",

                "weekly"

            ]

        ):



            intent = "trend"



            order_by = None



            date_column = (

                schema.get(

                    "date_column"

                )

            )



            if (

                date_column

                and date_column

                not in dimensions

            ):



                dimensions.append(

                    date_column

                )



        # -----------------------------------------------------

        # DISTRIBUTION

        # -----------------------------------------------------



        elif self._has_any(

            q,

            [

                "distribution",

                "breakdown",

                "share",

                "percentage"

            ]

        ):



            intent = "distribution"



            order_by = None



        # -----------------------------------------------------

        # COMPARE

        # -----------------------------------------------------



        elif (

            "compare" in q

            or "comparison" in q

            or "versus" in q

            or " vs " in q

        ):



            intent = "compare"



            order_by = None



        # -----------------------------------------------------

        # COUNT

        # -----------------------------------------------------



        elif (

            aggregation == "count"

            and not dimensions

        ):



            intent = "count"



            order_by = None



        else:



            intent = "aggregate"



            order_by = None



        result = {

            "intent":

                intent,

            "metric":

                metric,

            "dimensions":

                dimensions,

            "filters":

                filters,

            "limit":

                None

                if (

                    intent == "count"

                    and not dimensions

                )

                else 10,

            "aggregation":

                aggregation,

            "order_by":

                order_by

        }



        logger.info(

            f"Fallback parsed intent: {result}"

        )



        return result



    # =========================================================

    # HELPERS

    # =========================================================



    @staticmethod

    def _normalize_list(

        value

    ) -> list:



        if value is None:

            return []



        if isinstance(

            value,

            str

        ):



            return [value]



        if isinstance(

            value,

            list

        ):



            return value



        return []



    @staticmethod

    def _normalize_limit(

        value

    ):



        try:



            if value is None:

                return 10



            value = int(

                value

            )



            if value <= 0:

                return 10



            return min(

                value,

                1000

            )



        except (

            TypeError,

            ValueError

        ):



            return 10



    @staticmethod

    def _aggregation_alias(

        metric,

        aggregation

    ):



        if metric == "*":

            return "count"



        if aggregation == "count":

            return "total_count"



        if not metric:

            return None



        return (

            f"{aggregation}_{metric}"

        )



    @staticmethod

    def _has_any(

        q: str,

        values: list

    ) -> bool:



        return any(

            value in q

            for value in values

        )



    @staticmethod

    def _find_metric(

        columns,

        keywords

    ):



        for column in (

            columns or []

        ):



            lower = str(

                column

            ).lower()



            for keyword in keywords:



                if (

                    keyword.lower()

                    in lower

                ):



                    return column



        return None