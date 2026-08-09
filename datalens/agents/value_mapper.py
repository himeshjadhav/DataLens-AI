"""
Value Mapper
============

Converts encoded categorical values into human-readable labels
for display purposes.

IMPORTANT
---------
- Does NOT modify the original dataset.
- Does NOT modify SQL.
- Does NOT change filter values.
- Only changes values used for display.
- Works on SQL result DataFrames.
"""

import pandas as pd

from utils.logger import setup_logger


logger = setup_logger(__name__)


class ValueMapper:

    # =========================================================
    # VERIFIED / DISPLAY MAPPINGS
    # =========================================================
    #
    # These mappings are ONLY for display.
    #
    # If a value is not present in a mapping, the original
    # value is returned unchanged.
    #
    # =========================================================

    DEFAULT_MAPPINGS = {

        # -----------------------------------------------------
        # HEALTHCARE DATASET
        # -----------------------------------------------------

        # The current dataset uses:
        # 1 = emergency
        # 2 = trauma
        # 3 = urgent
        #
        # Emergency -> 1 is also confirmed by the SQL filter
        # resolution shown in the application logs.
        #
        "type_of_admission": {
            1: "Emergency",
            2: "Trauma",
            3: "Urgent",
        },

        # Healthcare hospital type codes.
        #
        # The encoded dataset contains 0-6.
        # These are categorical hospital-type codes rather
        # than meaningful numeric measurements.
        #
        # We display them as readable code labels instead of
        # pretending that 0/1/2 have numeric meaning.
        #
        "hospital_type_code": {
            0: "Hospital Type A",
            1: "Hospital Type B",
            2: "Hospital Type C",
            3: "Hospital Type D",
            4: "Hospital Type E",
            5: "Hospital Type F",
            6: "Hospital Type G",
        },

        # -----------------------------------------------------
        # WARD TYPE
        # -----------------------------------------------------

        "ward_type": {
            0: "Ward Type 0",
            1: "Ward Type 1",
            2: "Ward Type 2",
        },

        # -----------------------------------------------------
        # SEVERITY
        # -----------------------------------------------------

        "severity_of_illness": {
            0: "Severity 0",
            1: "Severity 1",
            2: "Severity 2",
        },

        # -----------------------------------------------------
        # DEPARTMENT
        # -----------------------------------------------------
        #
        # The result currently contains encoded department
        # values. Until the exact encoding used during dataset
        # preprocessing is confirmed, don't invent department
        # names.
        #
        "department": {
        },

        # -----------------------------------------------------
        # HOSPITAL REGION
        # -----------------------------------------------------

        "hospital_region_code": {
        },

        # -----------------------------------------------------
        # WARD FACILITY
        # -----------------------------------------------------

        "ward_facility_code": {
        },

        # -----------------------------------------------------
        # CITY CODES
        # -----------------------------------------------------

        "city_code_hospital": {
        },

        "city_code_patient": {
        },
    }


    # =========================================================
    # INITIALIZE
    # =========================================================

    def __init__(
        self,
        mappings=None
    ):

        # Deep-ish copy so custom mappings do not mutate the
        # class-level dictionary.

        self.mappings = {

            column: dict(mapping)

            for column, mapping
            in self.DEFAULT_MAPPINGS.items()
        }

        # -----------------------------------------------------
        # CUSTOM MAPPINGS
        # -----------------------------------------------------

        if mappings:

            for column, mapping in mappings.items():

                column_key = str(
                    column
                ).strip().lower()

                if not isinstance(
                    mapping,
                    dict
                ):

                    logger.warning(
                        f"Ignoring invalid mapping for "
                        f"'{column_key}'"
                    )

                    continue

                self.mappings[
                    column_key
                ] = dict(mapping)


    # =========================================================
    # NORMALIZE LOOKUP KEY
    # =========================================================

    @staticmethod
    def _normalize_key(
        value
    ):
        """
        Convert values such as:

            1
            1.0
            "1"
            "1.0"

        into a consistent lookup key.
        """

        if value is None:
            return None

        # Keep booleans separate from integers.

        if isinstance(
            value,
            bool
        ):

            return value

        # Integer values.

        if isinstance(
            value,
            int
        ):

            return value

        # Floating-point values.

        if isinstance(
            value,
            float
        ):

            if value.is_integer():

                return int(value)

            return value

        # Strings.

        string_value = str(
            value
        ).strip()

        if not string_value:
            return string_value

        try:

            numeric_value = float(
                string_value
            )

            if numeric_value.is_integer():

                return int(
                    numeric_value
                )

        except Exception:
            pass

        return string_value


    # =========================================================
    # MAP SINGLE VALUE
    # =========================================================

    def map_value(
        self,
        column,
        value
    ):
        """
        Convert one encoded categorical value into a
        display-friendly value.
        """

        if value is None:
            return value

        # Preserve NaN.

        try:

            if pd.isna(value):
                return value

        except Exception:
            pass

        column_key = str(
            column
        ).strip().lower()

        mapping = self.mappings.get(
            column_key
        )

        # No mapping registered.

        if not mapping:
            return value

        # -----------------------------------------------------
        # DIRECT LOOKUP
        # -----------------------------------------------------

        if value in mapping:

            return mapping[
                value
            ]

        # -----------------------------------------------------
        # NORMALIZED LOOKUP
        # -----------------------------------------------------

        normalized_value = self._normalize_key(
            value
        )

        if normalized_value in mapping:

            return mapping[
                normalized_value
            ]

        # -----------------------------------------------------
        # STRING KEY LOOKUP
        # -----------------------------------------------------

        string_value = str(
            value
        ).strip()

        if string_value in mapping:

            return mapping[
                string_value
            ]

        # -----------------------------------------------------
        # NUMERIC COMPATIBILITY
        # -----------------------------------------------------

        try:

            numeric_value = int(
                float(string_value)
            )

            if numeric_value in mapping:

                return mapping[
                    numeric_value
                ]

            numeric_string = str(
                numeric_value
            )

            if numeric_string in mapping:

                return mapping[
                    numeric_string
                ]

        except Exception:
            pass

        # -----------------------------------------------------
        # UNKNOWN VALUE
        # -----------------------------------------------------

        return value


    # =========================================================
    # MAP DATAFRAME
    # =========================================================

    def map_dataframe(
        self,
        df
    ):
        """
        Return a COPY of the DataFrame with known categorical
        values converted into display-friendly labels.
        """

        if df is None:

            return df

        if not isinstance(
            df,
            pd.DataFrame
        ):

            logger.warning(
                "ValueMapper received non-DataFrame input"
            )

            return df

        if df.empty:

            return df.copy()

        result = df.copy()

        # -----------------------------------------------------
        # PROCESS EACH COLUMN
        # -----------------------------------------------------

        for column in result.columns:

            column_key = str(
                column
            ).strip().lower()

            mapping = self.mappings.get(
                column_key
            )

            # No mapping for this column.

            if not mapping:
                continue

            try:

                result[column] = result[
                    column
                ].map(
                    lambda value:
                    self.map_value(
                        column,
                        value
                    )
                )

                logger.debug(
                    f"Mapped display values for "
                    f"column '{column}'"
                )

            except Exception as e:

                logger.warning(
                    f"Could not map column "
                    f"'{column}': {e}"
                )

        return result


    # =========================================================
    # MAP RECORDS
    # =========================================================

    def map_records(
        self,
        records
    ):
        """
        Map a list of dictionary records.
        """

        if not records:

            return records

        mapped_records = []

        for record in records:

            if not isinstance(
                record,
                dict
            ):

                mapped_records.append(
                    record
                )

                continue

            mapped = {}

            for column, value in record.items():

                mapped[column] = self.map_value(
                    column,
                    value
                )

            mapped_records.append(
                mapped
            )

        return mapped_records


    # =========================================================
    # MAP RESULT
    # =========================================================

    def map_result(
        self,
        df
    ):
        """
        Main public method.

        Used by pipeline.py before:

        - Chart generation
        - Table generation
        - Display serialization

        It never changes the original DataFrame.
        """

        if df is None:

            return df

        try:

            return self.map_dataframe(
                df
            )

        except Exception as e:

            logger.warning(
                f"Result mapping failed: {e}"
            )

            return df.copy()


    # =========================================================
    # ADD MAPPING
    # =========================================================

    def add_mapping(
        self,
        column,
        mapping
    ):
        """
        Add or replace a mapping at runtime.
        """

        column_key = str(
            column
        ).strip().lower()

        if not isinstance(
            mapping,
            dict
        ):

            raise ValueError(
                "Mapping must be a dictionary."
            )

        self.mappings[
            column_key
        ] = dict(mapping)

        logger.info(
            f"Value mapping registered for "
            f"'{column_key}'"
        )


    # =========================================================
    # UPDATE MAPPING
    # =========================================================

    def update_mapping(
        self,
        column,
        mapping
    ):
        """
        Update an existing mapping without deleting
        previously registered values.
        """

        column_key = str(
            column
        ).strip().lower()

        if not isinstance(
            mapping,
            dict
        ):

            raise ValueError(
                "Mapping must be a dictionary."
            )

        if column_key not in self.mappings:

            self.mappings[
                column_key
            ] = {}

        self.mappings[
            column_key
        ].update(
            mapping
        )

        logger.info(
            f"Value mapping updated for "
            f"'{column_key}'"
        )


    # =========================================================
    # GET MAPPING
    # =========================================================

    def get_mapping(
        self,
        column
    ):
        """
        Return mapping for a column.
        """

        return self.mappings.get(
            str(column)
            .strip()
            .lower(),
            {}
        )


    # =========================================================
    # CHECK MAPPING
    # =========================================================

    def has_mapping(
        self,
        column
    ):
        """
        Return True if a usable mapping exists.
        """

        mapping = self.mappings.get(
            str(column)
            .strip()
            .lower()
        )

        return bool(
            mapping
        )


    # =========================================================
    # LIST MAPPED COLUMNS
    # =========================================================

    def mapped_columns(
        self
    ):
        """
        Return columns that currently have mappings.
        """

        return [
            column

            for column, mapping
            in self.mappings.items()

            if mapping
        ]


    # =========================================================
    # DEBUG MAPPING
    # =========================================================

    def describe(
        self
    ):
        """
        Useful for debugging the active mapper.
        """

        return {

            column: dict(mapping)

            for column, mapping
            in self.mappings.items()

            if mapping
        }