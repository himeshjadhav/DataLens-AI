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



import asyncio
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



            response = await asyncio.to_thread(
                generate_response,
                prompt,
                512,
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

        if (
            question_aggregation in {"sum", "avg", "min", "max"}
            and parsed.get("metric") in {None, "", "*"}
        ):
            inferred_metric = self._metric_from_question(q, schema)
            if inferred_metric:
                parsed["metric"] = inferred_metric

        if re.search(r"\b(?:years?\s+at\s+(?:the\s+)?company|company\s+tenure)\b", q):
            years_at_company = self._find_metric(
                schema.get("metric_columns", []),
                ["yearsatcompany", "years_at_company"],
            )
            if years_at_company:
                parsed["metric"] = years_at_company

        if question_aggregation and question_aggregation != "count" and parsed.get("intent") == "count":
            parsed["intent"] = "aggregate"

        # DIMENSION DETECTION

        # =====================================================



        for detected_dimension in self._dimensions_from_question(q, schema):
            if detected_dimension not in parsed["dimensions"]:
                parsed["dimensions"].append(detected_dimension)

        if (
            re.search(r"\bsub[\s_-]*categor(?:y|ies)\b", q)
            and not re.search(r"(?<![a-z0-9_-])categor(?:y|ies)\b", q)
        ):
            parsed["dimensions"] = [
                dimension for dimension in parsed["dimensions"]
                if self._canonical_column_name(dimension) != "category"
            ]

        grouping_match = re.search(
            r"\b(?:by|across|per|for each|in each|for every|grouped by|broken down by)\b(.+)$",
            q,
        )
        if grouping_match:
            grouping_text = re.split(
                r"\b(?:by|across|per|for each|in each|for every|grouped by|broken down by)\b",
                q,
            )[-1]
            metric_columns = {
                self._canonical_column_name(column)
                for column in (schema.get("metric_columns", []) or [])
            }
            for key in ("revenue_column", "profit_column", "quantity_column"):
                if schema.get(key):
                    metric_columns.add(self._canonical_column_name(schema[key]))

            non_metric_dimensions = [
                dimension for dimension in parsed["dimensions"]
                if self._canonical_column_name(dimension) not in metric_columns
            ]
            cleaned_dimensions = []
            for dimension in parsed["dimensions"]:
                if self._canonical_column_name(dimension) not in metric_columns:
                    cleaned_dimensions.append(dimension)
                    continue

                readable = re.sub(r"[_-]+", " ", str(dimension).strip().lower())
                field_pattern = r"\b" + r"[\s_-]+".join(
                    re.escape(part) for part in readable.split() if part
                ) + r"\b"
                explicitly_grouped = re.search(field_pattern, grouping_text) is not None
                used_as_aggregate = re.search(
                    r"\b(?:total|sum|average|avg|mean|maximum|max|minimum|min)\s+" + field_pattern,
                    grouping_text,
                ) is not None
                is_top_n = self._has_any(q, ["top", "best", "highest", "largest", "most"])
                if explicitly_grouped and not used_as_aggregate and not (
                    is_top_n and non_metric_dimensions
                ):
                    cleaned_dimensions.append(dimension)
            parsed["dimensions"] = cleaned_dimensions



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

        ) and not re.search(r"\bat\s+(?:least|most)\b", q):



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

        ) and not re.search(r"\bat\s+(?:least|most)\b", q):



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



        if self._is_trend_question(q, schema):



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



        explicit_grouping = re.search(
            r"\b(?:by|across|per|for each|in each|for every|grouped by|broken down by)\b",
            q,
        ) is not None
        is_ranked_question = self._has_any(
            q,
            ["top", "best", "highest", "largest", "most", "bottom", "worst", "lowest", "least"],
        )
        is_distribution_question = self._has_any(
            q,
            ["distribution", "share", "percentage", "percent", "breakdown", "pie chart", "donut chart"],
        )
        if (
            not explicit_grouping
            and not is_ranked_question
            and not is_distribution_question
            and parsed.get("intent") in {"aggregate", "count"}
        ):
            # Preserve scalar requests even if the LLM guesses dimensions.
            parsed["dimensions"] = []

        # Row-retrieval wording with explicit filters should return matching
        # records instead of aggregating the filtered measure.
        asks_for_rows = bool(
            re.match(r"^\s*(?:find|list|show|display|retrieve|get)\b", q)
        )
        asks_for_aggregate = self._has_any(
            q,
            [
                "sum", "total", "average", "avg", "mean", "count",
                "maximum", "minimum", "highest", "lowest", "trend",
                "over time", "growth", "compare", "comparison", "distribution",
                "breakdown", "percentage", "percent", "rate",
            ],
        )
        if asks_for_rows and parsed["filters"] and not asks_for_aggregate:
            parsed["intent"] = "detail"
            parsed["metric"] = "*"
            parsed["aggregation"] = None
            parsed["dimensions"] = []
            parsed["order_by"] = None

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

    def _dimensions_from_question(self, q: str, schema: dict) -> list:
        """Return all schema columns explicitly named as grouping dimensions."""
        dimensions = []

        def add(column):
            if column and column not in dimensions:
                dimensions.append(column)

        # Keep the existing semantic mappings, then discover additional
        # requested fields from the grouping clause (e.g. age, gender, overtime).
        add(self._dimension_from_question(q, schema))

        grouping = re.search(
            r"\b(?:by|across|per|for each|in each|for every|grouped by|broken down by)\b(.+)$",
            q,
        )
        if not grouping:
            return dimensions

        grouping_text = grouping.group(1)
        explicit_dimension = self._dimension_from_question(q, schema)
        metric_columns = {
            self._canonical_column_name(column)
            for column in (schema.get("metric_columns", []) or [])
        }
        for semantic_key in ("revenue_column", "profit_column", "quantity_column"):
            semantic_column = schema.get(semantic_key)
            if semantic_column:
                metric_columns.add(self._canonical_column_name(semantic_column))

        grouping_match = re.search(
            r"\b(?:by|across|per|for each|in each|for every|grouped by|broken down by)\b",
            q,
        )
        subject_text = q[:grouping_match.start()] if grouping_match else ""
        for column in schema.get("category_columns", []) or []:
            readable = re.sub(r"[_-]+", " ", str(column).strip().lower())
            words = readable.split()
            forms = [words]
            if words:
                plural = list(words)
                plural[-1] = (
                    plural[-1][:-1] + "ies"
                    if plural[-1].endswith("y")
                    else plural[-1] + "s"
                )
                forms.append(plural)
            if any(
                re.search(
                    r"\b" + r"[\s_-]+".join(re.escape(part) for part in form) + r"\b",
                    subject_text,
                )
                for form in forms
                if form
            ):
                add(column)

        for column in self._all_schema_columns(schema):
            readable = re.sub(r"[_-]+", " ", str(column).strip().lower())
            if not readable:
                continue
            pattern = r"\b" + r"[\s_-]+".join(
                re.escape(part) for part in readable.split()
            ) + r"\b"
            metric_used_as_aggregate = (
                self._canonical_column_name(column) in metric_columns
                and (
                    explicit_dimension is not None
                    or any(
                        self._canonical_column_name(dimension)
                        != self._canonical_column_name(column)
                        for dimension in dimensions
                    )
                    or re.search(
                        r"\b(?:total|sum|average|avg|mean|maximum|max|minimum|min)\s+" + pattern,
                        grouping_text,
                    ) is not None
                )
            )
            if re.search(pattern, grouping_text) and not metric_used_as_aggregate:
                add(column)

        # Include common HR semantic aliases when the physical column has an
        # abbreviated or encoded name in the schema.
        aliases = {
            "age": ("age", "age group", "age band"),
            "gender": ("gender", "sex"),
            "overtime": ("overtime", "over time"),
            "job_role": ("job role", "jobrole", "role"),
            "marital_status": ("marital status", "marital"),
        }
        category_columns = schema.get("category_columns", []) or []
        available = self._all_schema_columns(schema)
        for key, terms in aliases.items():
            physical = schema.get(f"{key}_column")
            if not physical:
                physical = next(
                    (c for c in available if str(c).strip().lower().replace(" ", "_") == key),
                    None,
                )
            if not physical and key in {str(c).lower() for c in category_columns}:
                physical = next(c for c in category_columns if str(c).lower() == key)
            if physical and any(
                re.search(r"\b" + r"\s+".join(re.escape(p) for p in term.split()) + r"\b", grouping_text)
                for term in terms
            ):
                add(physical)

        if (
            re.search(r"\bsub[\s_-]*categor(?:y|ies)\b", q)
            and not re.search(r"(?<![a-z0-9_-])categor(?:y|ies)\b", q)
        ):
            dimensions = [
                dimension for dimension in dimensions
                if self._canonical_column_name(dimension) != "category"
            ]

        return dimensions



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



        def _column_match_pattern(column):
            # Match physical names such as MonthlyIncome against natural
            # language such as "monthly income", while retaining support for
            # underscores, spaces, and hyphens in schema names.
            spaced_name = re.sub(
                r"(?<=[a-z0-9])(?=[A-Z])",
                " ",
                str(column).strip(),
            )
            parts = [
                re.escape(part)
                for part in re.split(r"[\s_-]+", spaced_name)
                if part
            ]
            return r"[\s_-]*".join(parts)

        schema_columns = self._all_schema_columns(schema)
        all_column_patterns = [
            rf"\b{_column_match_pattern(column)}\b"
            for column in schema_columns
        ]
        next_column = "|".join(all_column_patterns) or r"(?!)"
        next_operator = (
            r"(?:not\s+in|not|in|is\s+not\s+null|is\s+null|is\s+not|"
            r"between|like|>=|<=|!=|<>|=|>|<|equal\s+to|equals|"
            r"is\s+at\s+least|is\s+at\s+most|is\s+greater\s+than|is\s+less\s+than|is|"
            r"after|before|at\s+least|at\s+most|greater\s+than|less\s+than)"
        )
        next_filter = rf"\s+and\s+(?:{next_column})\s*{next_operator}(?:\b|(?=\s))"
        value_end = (
            rf"(?={next_filter}|\s+(?:by|across|per|for each|in each|for every|grouped by)\b|[,;]|$)"
        )

        for column in schema_columns:
            column_name = str(column)
            column_pattern = _column_match_pattern(column_name)
            column_patterns = [rf"\b{column_pattern}\b"]
            if self._canonical_column_name(column_name).endswith("deposit"):
                column_patterns.append(r"\bdeposit\b")
            operator_pattern = (
                r"(?P<operator>not\s+in|not|in|is\s+not\s+null|is\s+null|"
                r"is\s+not|between|like|>=|<=|!=|<>|=|>|<|"
                r"equal\s+to|equals|is\s+at\s+least|is\s+at\s+most|"
                r"is\s+greater\s+than|is\s+less\s+than|is|after|before|at\s+least|at\s+most|"
                r"greater\s+than|less\s+than)"
            )
            match = None
            for pattern in column_patterns:
                match = re.search(
                    rf"{pattern}\s*{operator_pattern}\s*",
                    q,
                    flags=re.IGNORECASE,
                )
                if match:
                    break
            if not match:
                continue

            operator_text = re.sub(r"\s+", " ", match.group("operator").lower())
            if operator_text in {"is null", "is not null"}:
                operator = "IS" if operator_text == "is null" else "IS NOT"
                value = None
            else:
                remainder = q[match.end():]
                if operator_text == "between":
                    value_match = re.match(
                        rf"\s*([^,;]+?\s+and\s+[^,;]+?){value_end}",
                        remainder,
                    )
                else:
                    value_match = re.match(
                        rf"\s*(?:'([^']*)'|\"([^\"]*)\"|([^,;]+?)){value_end}",
                        remainder,
                    )
                if not value_match:
                    continue
                if operator_text == "between":
                    bounds = re.split(r"\s+and\s+", value_match.group(1), maxsplit=1)
                    if len(bounds) != 2:
                        continue
                    value = [
                        part.strip().strip("'\"").rstrip(".,!?;:")
                        for part in bounds
                    ]
                else:
                    value = next((group for group in value_match.groups() if group is not None), None)
                    if value is not None and value_match.group(3) is not None:
                        value = value.strip().rstrip(".,!?;:")
                operator = {
                    "equal to": "=", "equals": "=", "is": "=",
                    "not": "!=",
                    "after": ">", "greater than": ">", "is greater than": ">",
                    "at least": ">=", "is at least": ">=",
                    "before": "<", "less than": "<", "is less than": "<",
                    "at most": "<=", "is at most": "<=",
                }.get(operator_text, operator_text.upper() if operator_text in {"like", "between"} else operator_text)

            filters.append({"column": column, "operator": operator, "value": value})

        overtime_column = next((
            column for column in schema_columns
            if self._canonical_column_name(column) == "overtime"
        ), None)
        if overtime_column and re.search(
            r"\b(?:work|works|working|on)\s+over[\s_-]*time\b|\bovertime\s+(?:employees|staff|workers)\b",
            q,
        ):
            value = (
                "No"
                if re.search(r"\b(?:no|without|not)\s+(?:work\s+)?overtime\b", q)
                else "Yes"
            )
            filters.append({"column": overtime_column, "operator": "=", "value": value})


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

            "not in",

            "between",

            "like",

            "is",

            "is not"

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



            value = item.get("value")

            if operator in {"is", "is not"}:
                if value is not None and str(value).strip().lower() != "null":
                    operator = "=" if operator == "is" else "!="
                else:
                    value = None

            if value is None and operator not in {"is", "is not"}:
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

                    ).strip().rstrip(".,!?;:").casefold()

                    ==

                    str(

                        new_filter["value"]

                    ).strip().rstrip(".,!?;:").casefold()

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



        dimensions = self._dimensions_from_question(q, schema)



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



        elif self._is_trend_question(q, schema):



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
    def _is_trend_question(q: str, schema: dict) -> bool:
        explicit_trend_terms = (
            "trend",
            "over time",
            "growth",
            "year over year",
            "year-over-year",
            "month over month",
            "month-over-month",
        )
        if any(term in q for term in explicit_trend_terms):
            return True

        # A periodic adjective can be part of a metric name, e.g. "monthly
        # income". Infer a trend from it only when a date field is available.
        return bool(schema.get("date_column")) and any(
            term in q for term in ("monthly", "daily", "yearly", "weekly")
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
