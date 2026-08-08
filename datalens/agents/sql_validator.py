import re

from utils.logger import setup_logger


logger = setup_logger(__name__)


class SQLValidator:

    def validate(
        self,
        sql: str
    ) -> str:

        if not sql:
            return sql

        try:

            # Remove markdown
            sql = (
                sql
                .replace("```sql", "")
                .replace("```", "")
                .strip()
            )

            # Remove trailing semicolon
            sql = sql.rstrip(";")

            # -------------------------------------------------
            # LIMIT SANITIZATION
            # -------------------------------------------------

            limit_match = re.search(
                r"\bLIMIT\s+(\d+)",
                sql,
                flags=re.IGNORECASE
            )

            if limit_match:

                limit = int(
                    limit_match.group(1)
                )

                limit = max(
                    1,
                    min(
                        limit,
                        100
                    )
                )

                sql = re.sub(
                    r"\bLIMIT\s+\d+",
                    f"LIMIT {limit}",
                    sql,
                    flags=re.IGNORECASE
                )

            # -------------------------------------------------
            # REMOVE EMPTY ORDER BY
            # -------------------------------------------------

            sql = re.sub(
                r"\bORDER\s+BY\s*$",
                "",
                sql,
                flags=re.IGNORECASE
            ).strip()

            # -------------------------------------------------
            # ENSURE LIMIT FOR SELECT
            # -------------------------------------------------

            if (
                sql.upper().startswith("SELECT")
                and "LIMIT" not in sql.upper()
            ):

                sql += "\nLIMIT 100"

            logger.info(
                "SQL Validator cleaned SQL"
            )

            return sql

        except Exception as e:

            logger.error(
                f"SQL validation failed: {e}"
            )

            return sql