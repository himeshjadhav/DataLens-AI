import re

import pandas as pd

from utils.logger import setup_logger

logger = setup_logger(__name__)


class SchemaAgent:

    def analyze(self, columns: list[str], df=None) -> dict:
        """
        Dataset-independent schema intelligence.

        Uses:
        - column names
        - pandas dtypes
        - uniqueness/cardinality
        - semantic keyword matching

        The optional df argument makes the classification
        much more reliable than column-name matching alone.
        """

        actual_columns = [
            str(c).strip()
            for c in columns
        ]

        normalized = {
            str(c).strip().lower(): str(c).strip()
            for c in columns
        }

        cols = list(normalized.keys())

        schema = {
            "domain": "general",

            "date_column": None,
            "entity_column": None,

            "metric_columns": [],
            "category_columns": [],
            "identifier_columns": [],

            # Business
            "revenue_column": None,
            "profit_column": None,
            "product_column": None,
            "customer_column": None,
            "quantity_column": None,

            # Healthcare
            "patient_column": None,
            "diagnosis_column": None,
            "hospital_column": None,
            "department_column": None,

            # Finance
            "transaction_column": None,
            "account_column": None,

            # Generic
            "region_column": None,
        }

        # -------------------------------------------------
        # Helpers
        # -------------------------------------------------

        def actual(name):
            if name is None:
                return None

            return normalized.get(
                str(name).lower(),
                name
            )

        def find_exact(candidates):
            for candidate in candidates:
                candidate = candidate.lower()

                if candidate in normalized:
                    return normalized[candidate]

            return None

        def contains_any(name, keywords):
            name = name.lower()

            return any(
                keyword in name
                for keyword in keywords
            )

        # -------------------------------------------------
        # DATE DETECTION
        # -------------------------------------------------

        date_candidates = [
            "order_date",
            "transaction_date",
            "admission_date",
            "discharge_date",
            "appointment_date",
            "created_at",
            "updated_at",
            "timestamp",
            "date",
        ]

        schema["date_column"] = find_exact(
            date_candidates
        )

        if schema["date_column"] is None:

            for col in cols:
                normalized_name = re.sub(r"[^a-z0-9]+", "_", col)
                if re.search(r"(?:^|_)(?:date|datetime|timestamp)(?:$|_)", normalized_name):

                    schema["date_column"] = actual(col)
                    break

        # -------------------------------------------------
        # IDENTIFIER DETECTION
        # -------------------------------------------------

        identifier_candidates = [
            "patientid",
            "patient_id",
            "customer_id",
            "customerid",
            "account_id",
            "accountid",
            "transaction_id",
            "transactionid",
            "product_id",
            "productid",
            "employee_id",
            "employeeid",
            "order_id",
            "orderid",
            "case_id",
            "caseid",
            "id",
        ]

        for candidate in identifier_candidates:

            if candidate in normalized:

                col = normalized[candidate]

                if col not in schema["identifier_columns"]:
                    schema["identifier_columns"].append(col)

        # Generic ID suffix/pattern
        for col in cols:

            normalized_name = re.sub(r"[^a-z0-9]+", "_", col)
            name_parts = [part for part in normalized_name.split("_") if part]
            identifier_suffixes = {
                "id", "identifier", "number", "num", "reference", "ref",
                "key", "uuid", "guid", "code", "serial",
            }
            if name_parts and name_parts[-1] in identifier_suffixes:

                real_col = actual(col)

                if real_col not in schema[
                    "identifier_columns"
                ]:

                    schema[
                        "identifier_columns"
                    ].append(real_col)

            elif col.endswith("id") and actual(col) not in schema["identifier_columns"]:
                # Preserve detection for compact names such as warehouseid.
                schema["identifier_columns"].append(actual(col))

        # -------------------------------------------------
        # HEALTHCARE SEMANTIC DETECTION
        # -------------------------------------------------

        schema["patient_column"] = find_exact([
            "patientid",
            "patient_id",
            "patient",
            "patient_number",
            "patient_name",
        ])

        schema["diagnosis_column"] = find_exact([
            "diagnosis",
            "diagnosis_code",
            "disease",
            "condition",
            "medical_condition",
        ])

        # IMPORTANT:
        # Do NOT match every column containing "hospital".
        #
        # hospital_type_code
        # city_code_hospital
        # hospital_region_code
        # available_extra_rooms_in_hospital
        #
        # are not the hospital entity itself.

        schema["hospital_column"] = find_exact([
            "hospital_code",
            "hospital_id",
            "hospital_name",
            "hospital",
            "facility_code",
            "facility_id",
            "facility_name",
        ])

        schema["department_column"] = find_exact([
            "department",
            "department_name",
            "hospital_department",
        ])

        # -------------------------------------------------
        # BUSINESS SEMANTIC DETECTION
        # -------------------------------------------------

        schema["revenue_column"] = find_exact([
            "sales",
            "revenue",
            "total_sales",
            "total_revenue",
            "billing_amount",
            "amount",
            "admission_deposit",
        ])

        schema["profit_column"] = None

        for col in cols:

            if "profit" in col:
                schema["profit_column"] = actual(col)
                break

        schema["product_column"] = find_exact([
            "product_name",
            "product",
            "product_id",
        ])

        schema["customer_column"] = find_exact([
            "customer_name",
            "customer",
            "customer_id",
            "customerid",
        ])

        schema["quantity_column"] = find_exact([
            "quantity",
            "qty",
            "units_sold",
            "units",
        ])

        schema["region_column"] = find_exact([
            "region",
            "state",
            "country",
            "hospital_region_code",
        ])

        # -------------------------------------------------
        # FINANCE
        # -------------------------------------------------

        schema["transaction_column"] = find_exact([
            "transaction_id",
            "transactionid",
            "transaction",
        ])

        schema["account_column"] = find_exact([
            "account_id",
            "accountid",
            "account",
        ])

        # -------------------------------------------------
        # ENTITY
        # -------------------------------------------------

        if schema["patient_column"]:

            schema["entity_column"] = (
                schema["patient_column"]
            )

        elif schema["customer_column"]:

            schema["entity_column"] = (
                schema["customer_column"]
            )

        elif schema["account_column"]:

            schema["entity_column"] = (
                schema["account_column"]
            )

        elif schema["transaction_column"]:

            schema["entity_column"] = (
                schema["transaction_column"]
            )

        elif schema["product_column"]:

            schema["entity_column"] = (
                schema["product_column"]
            )

        elif schema["identifier_columns"]:

            schema["entity_column"] = (
                schema["identifier_columns"][0]
            )

        # -------------------------------------------------
        # NUMERIC / CATEGORY DETECTION
        # -------------------------------------------------

        if df is not None:

            try:

                for col in actual_columns:

                    if col not in df.columns:
                        continue

                    series = df[col]
                    lower = col.lower()

                    # Prefer the dataset's actual datetime dtype over column
                    # naming so domains with fields like "Invoice Date" work.
                    if pd.api.types.is_datetime64_any_dtype(series):
                        if schema["date_column"] is None:
                            schema["date_column"] = col
                        continue

                    if col == schema["date_column"]:
                        continue

                    is_identifier = col.lower() in {
                        value.lower() for value in schema["identifier_columns"]
                    }
                    if is_identifier:
                        continue

                    unique_count = int(series.nunique(dropna=True))
                    numeric = pd.api.types.is_numeric_dtype(series)
                    boolean = pd.api.types.is_bool_dtype(series)

                    if boolean:
                        if col not in schema["category_columns"]:
                            schema["category_columns"].append(col)
                        continue

                    if numeric:
                        # Low-cardinality integer fields are often encoded
                        # categories (status/gender/class codes). Keep strong
                        # measures numeric even when a small sample has few
                        # distinct values.
                        category_name_terms = {
                            "category", "type", "status", "gender", "sex",
                            "segment", "department", "region", "country",
                            "state", "city", "severity", "ward", "admission",
                            "diagnosis", "disease", "attrition", "marital",
                            "overtime", "education", "level", "class", "flag",
                            "year", "month", "quarter",
                        }
                        measure_name_terms = {
                            "amount", "sales", "revenue", "profit", "income",
                            "salary", "wage", "cost", "price", "quantity",
                            "qty", "units", "balance", "distance", "weight",
                            "height", "duration", "hours", "age", "rate",
                            "percent", "ratio", "score", "deposit", "stay",
                            "visitor", "visitors",
                        }
                        name_parts = set(re.findall(r"[a-z0-9]+", lower))
                        named_category = bool(name_parts & category_name_terms)
                        named_measure = bool(name_parts & measure_name_terms)
                        integer = pd.api.types.is_integer_dtype(series)
                        low_cardinality_code = (
                            integer and 2 <= unique_count <= 20 and not named_measure
                        )

                        is_categorical = (
                            (named_category and not named_measure)
                            or low_cardinality_code
                        )
                        if is_categorical:
                            if col not in schema["category_columns"]:
                                schema["category_columns"].append(col)

                        if not is_categorical and col not in schema["metric_columns"]:
                            schema["metric_columns"].append(col)
                    elif (
                        unique_count
                        <= max(50, int(len(series) * 0.10))
                    ):
                        if col not in schema["category_columns"]:
                            schema["category_columns"].append(col)

            except Exception as e:

                logger.warning(
                    f"Advanced type detection failed: {e}"
                )

        # -------------------------------------------------
        # CATEGORY KEYWORDS
        # -------------------------------------------------

        category_keywords = [
            "category",
            "type",
            "status",
            "gender",
            "segment",
            "department",
            "region",
            "country",
            "state",
            "city",
            "severity",
            "ward",
            "admission",
            "diagnosis",
            "disease",
        ]

        for col in cols:

            real_col = actual(col)

            if contains_any(
                col,
                category_keywords
            ):

                # Do not relabel a clearly recognized numeric measure as a
                # category merely because its name contains a category word.
                if (
                    real_col not in schema["metric_columns"]
                    and real_col not in schema["category_columns"]
                ):

                    schema[
                        "category_columns"
                    ].append(real_col)

        # -------------------------------------------------
        # REMOVE IDENTIFIERS FROM CATEGORIES
        # -------------------------------------------------

        schema["category_columns"] = [
            col
            for col in schema["category_columns"]
            if col not in schema[
                "identifier_columns"
            ]
        ]

        # -------------------------------------------------
        # DOMAIN DETECTION
        # -------------------------------------------------

        healthcare_keywords = [
            "patient",
            "diagnosis",
            "hospital",
            "doctor",
            "medication",
            "treatment",
            "admission",
            "discharge",
            "readmission",
            "medical",
            "ward",
            "severity",
            "bed",
        ]

        finance_keywords = [
            "transaction",
            "account",
            "loan",
            "credit",
            "debit",
            "balance",
            "fraud",
            "interest",
            "payment",
        ]

        retail_keywords = [
            "product",
            "customer",
            "sales",
            "quantity",
            "order",
            "discount",
            "profit",
            "revenue",
        ]

        hr_keywords = [
            "employee",
            "salary",
            "attrition",
            "performance",
            "job",
            "experience",
            "hire",
        ]

        marketing_keywords = [
            "campaign",
            "conversion",
            "lead",
            "click",
            "impression",
            "marketing",
            "engagement",
        ]

        logistics_keywords = [
            "shipment",
            "delivery",
            "warehouse",
            "inventory",
            "supplier",
            "shipping",
        ]

        scores = {
            "healthcare": 0,
            "finance": 0,
            "retail": 0,
            "hr": 0,
            "marketing": 0,
            "logistics": 0,
        }

        for col in cols:

            for domain, keywords in [
                (
                    "healthcare",
                    healthcare_keywords
                ),
                (
                    "finance",
                    finance_keywords
                ),
                (
                    "retail",
                    retail_keywords
                ),
                (
                    "hr",
                    hr_keywords
                ),
                (
                    "marketing",
                    marketing_keywords
                ),
                (
                    "logistics",
                    logistics_keywords
                ),
            ]:

                if contains_any(
                    col,
                    keywords
                ):

                    scores[domain] += 1

        # Strong semantic signals
        if schema["patient_column"]:
            scores["healthcare"] += 5

        if schema["diagnosis_column"]:
            scores["healthcare"] += 4

        if schema["hospital_column"]:
            scores["healthcare"] += 4

        if schema["transaction_column"]:
            scores["finance"] += 4

        if schema["account_column"]:
            scores["finance"] += 3

        if schema["product_column"]:
            scores["retail"] += 3

        detected_domain = max(
            scores,
            key=scores.get
        )

        if scores[detected_domain] > 0:
            schema["domain"] = detected_domain

        # -------------------------------------------------
        # LOGGING
        # -------------------------------------------------

        logger.info(
            f"Domain detected: {schema['domain']}"
        )

        logger.info(
            f"Schema detected: {schema}"
        )

        return schema
