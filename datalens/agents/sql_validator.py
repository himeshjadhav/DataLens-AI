import re

from utils.logger import setup_logger


logger = setup_logger(__name__)


class SQLValidator:
    """Conservatively validate and bound generated read-only SQL."""

    _FORBIDDEN_WORDS = {
        "INSERT", "UPDATE", "DELETE", "MERGE", "REPLACE",
        "CREATE", "DROP", "ALTER", "TRUNCATE", "COPY",
        "ATTACH", "DETACH", "PRAGMA", "INSTALL", "LOAD",
        "EXPORT", "IMPORT", "CALL", "SET", "RESET",
        "BEGIN", "COMMIT", "ROLLBACK", "VACUUM",
    }

    def validate(self, sql: str) -> str:
        if not isinstance(sql, str) or not sql.strip():
            raise ValueError("SQL must be a non-empty string.")

        cleaned = re.sub(r"^\s*```(?:sql)?\s*|\s*```\s*$", "", sql.strip(), flags=re.I)
        cleaned = self._remove_comments(cleaned).strip()
        tokens = self._tokenize(cleaned)
        if not tokens:
            raise ValueError("SQL contains no executable statement.")

        meaningful = [token for token in tokens if token[0] != ";"]
        semicolons = [i for i, token in enumerate(tokens) if token[0] == ";"]
        if semicolons and (len(semicolons) > 1 or semicolons[0] != len(tokens) - 1):
            raise ValueError("Only one SQL statement is allowed.")

        first_word = next((token[1] for token in meaningful if token[2] == "word"), "")
        if first_word.upper() not in {"SELECT", "WITH"}:
            raise ValueError("Only read-only SELECT queries are allowed.")

        words = [token[1].upper() for token in meaningful if token[2] == "word"]
        forbidden = self._FORBIDDEN_WORDS.intersection(words)
        if forbidden:
            raise ValueError(
                "SQL contains a disallowed statement or command: "
                + ", ".join(sorted(forbidden))
            )

        # A WITH clause must eventually produce a SELECT. Write commands are
        # blocked above, including inside CTEs.
        if first_word.upper() == "WITH" and not any(
            token[1] == "SELECT" and token[2] == "word" and token[3] == 0
            for token in meaningful
        ):
            raise ValueError("WITH queries must end in a SELECT statement.")

        cleaned = cleaned.rstrip().rstrip(";").rstrip()
        top_level_limits = [
            token for token in tokens
            if token[0].upper() == "LIMIT" and token[3] == 0
        ]
        if len(top_level_limits) > 1:
            raise ValueError("SQL contains multiple top-level LIMIT clauses.")

        if top_level_limits:
            limit_token = top_level_limits[0]
            following = next(
                (token for token in tokens if token[4] >= limit_token[5]),
                None,
            )
            if following is None or following[2] != "number" or not following[1].isdigit():
                raise ValueError("LIMIT must be a non-negative integer.")
            if following[5] < len(cleaned) and (
                cleaned[following[5]] == "."
                or cleaned[following[5]].isalnum()
                or cleaned[following[5]] == "_"
            ):
                raise ValueError("LIMIT must be a non-negative integer.")
            bounded = max(1, min(int(following[1]), 100))
            cleaned = (
                cleaned[:following[4]]
                + str(bounded)
                + cleaned[following[5]:]
            )
        else:
            cleaned += "\nLIMIT 100"

        logger.info("SQL Validator validated read-only SQL")
        return cleaned

    @staticmethod
    def _remove_comments(sql: str) -> str:
        """Remove SQL comments while leaving quoted strings and identifiers intact."""
        chars = list(sql)
        i = 0
        quote = None
        while i < len(sql):
            char = sql[i]
            if quote:
                if char == quote:
                    if i + 1 < len(sql) and sql[i + 1] == quote:
                        i += 2
                        continue
                    quote = None
                elif char == "\\" and quote == "'":
                    i += 2
                    continue
                i += 1
                continue
            if char in {"'", '"', "`"}:
                quote = char
                i += 1
                continue
            if sql.startswith("--", i):
                end = sql.find("\n", i)
                end = len(sql) if end < 0 else end
                for j in range(i, end):
                    chars[j] = " "
                i = end
                continue
            if sql.startswith("/*", i):
                end = sql.find("*/", i + 2)
                if end < 0:
                    raise ValueError("Unterminated SQL block comment.")
                for j in range(i, end + 2):
                    if chars[j] not in "\r\n":
                        chars[j] = " "
                i = end + 2
                continue
            i += 1
        if quote:
            raise ValueError("Unterminated quoted SQL value or identifier.")
        return "".join(chars)

    @staticmethod
    def _tokenize(sql: str) -> list:
        """Return (text, normalized, kind, depth, start, end) SQL tokens."""
        tokens = []
        i = 0
        depth = 0
        while i < len(sql):
            char = sql[i]
            if char.isspace():
                i += 1
                continue

            start = i
            if char in {"'", '"', "`"}:
                quote = char
                i += 1
                while i < len(sql):
                    if sql[i] == quote:
                        if i + 1 < len(sql) and sql[i + 1] == quote:
                            i += 2
                            continue
                        i += 1
                        break
                    if sql[i] == "\\" and quote == "'":
                        i += 2
                    else:
                        i += 1
                else:
                    raise ValueError("Unterminated SQL quoted token.")
                text = sql[start:i]
                tokens.append((text, text, "quoted", depth, start, i))
                continue

            if char == ")":
                depth -= 1
                if depth < 0:
                    raise ValueError("Unbalanced SQL parentheses.")
                tokens.append((char, char, "symbol", depth, start, start + 1))
                i += 1
                continue
            if char == "(":
                tokens.append((char, char, "symbol", depth, start, start + 1))
                depth += 1
                i += 1
                continue
            if char == ";":
                tokens.append((char, char, "symbol", depth, start, start + 1))
                i += 1
                continue

            word_match = re.match(r"[A-Za-z_][A-Za-z0-9_$]*", sql[i:])
            if word_match:
                text = word_match.group(0)
                i += len(text)
                tokens.append((text, text.upper(), "word", depth, start, i))
                continue

            number_match = re.match(r"\d+", sql[i:])
            if number_match:
                text = number_match.group(0)
                i += len(text)
                tokens.append((text, text, "number", depth, start, i))
                continue

            tokens.append((char, char, "symbol", depth, start, start + 1))
            i += 1

        if depth != 0:
            raise ValueError("Unbalanced SQL parentheses.")
        return tokens
