import re

from utils.logger import setup_logger

logger = setup_logger(__name__)


class SQLValidator:

    def validate(self, sql: str) -> str:

        if not sql:
            return sql

        try:

            # Remove markdown
            sql = (
                sql.replace("```sql", "")
                .replace("```", "")
                .strip()
            )

            # Remove semicolon
            sql = sql.rstrip(";")

            # -----------------------------
            # Fix ORDER BY alias
            # -----------------------------

            alias_match = re.search(
                r"AS\s+([A-Za-z_][A-Za-z0-9_]*)",
                sql,
                flags=re.IGNORECASE
            )

            if alias_match:

                alias = alias_match.group(1)

                order_match = re.search(
                    r"ORDER\s+BY\s+([A-Za-z_][A-Za-z0-9_]*)",
                    sql,
                    flags=re.IGNORECASE
                )

                if order_match:

                    current = order_match.group(1)

                    if current != alias:

                        sql = re.sub(
                            r"ORDER\s+BY\s+[A-Za-z_][A-Za-z0-9_]*",
                            f"ORDER BY {alias}",
                            sql,
                            flags=re.IGNORECASE
                        )

            # -----------------------------
            # Ensure LIMIT exists
            # -----------------------------

            if "LIMIT" not in sql.upper():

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