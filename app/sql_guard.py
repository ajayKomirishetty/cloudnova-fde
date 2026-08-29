from __future__ import annotations

import re


ALLOWED_TABLE = "invoices_clean"


FORBIDDEN = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|"
    r"TRUNCATE|COPY|ATTACH|DETACH|INSTALL|LOAD|PRAGMA|"
    r"CALL|EXPORT|IMPORT|SET|RESET"
    r")\b",
    re.IGNORECASE,
)


FORBIDDEN_FUNCTIONS = re.compile(
    r"\b("
    r"read_csv|read_csv_auto|read_parquet|read_json|"
    r"httpfs|glob|sqlite_scan|postgres_scan|mysql_scan|"
    r"http_get|http_post"
    r")\s*\(",
    re.IGNORECASE,
)


def validate_sql(sql: str) -> str:

    sql = sql.strip()

    if not sql:
        raise ValueError(
            "empty SQL"
        )

    # Permit a single trailing semicolon.
    if ";" in sql.rstrip(";"):
        raise ValueError(
            "multiple SQL statements are not allowed"
        )

    sql = sql.rstrip(";").strip()

    if not re.match(
        r"^SELECT\b",
        sql,
        flags=re.IGNORECASE,
    ):
        raise ValueError(
            "only SELECT statements are allowed"
        )

    if FORBIDDEN.search(sql):
        raise ValueError(
            "forbidden SQL operation"
        )

    if FORBIDDEN_FUNCTIONS.search(sql):
        raise ValueError(
            "forbidden SQL function"
        )

    if ALLOWED_TABLE not in sql.lower():
        raise ValueError(
            "query must reference invoices_clean"
        )

    tables = re.findall(
        r"\b(?:FROM|JOIN)\s+"
        r"([A-Za-z_][A-Za-z0-9_]*)",
        sql,
        flags=re.IGNORECASE,
    )

    unknown = [
        table
        for table in tables
        if table.lower() != ALLOWED_TABLE
    ]

    if unknown:
        raise ValueError(
            "query references non-allowlisted "
            f"tables: {unknown}"
        )

    return sql