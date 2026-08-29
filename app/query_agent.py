from __future__ import annotations

import json
import os
from typing import Any

import duckdb
from dotenv import load_dotenv
from openai import OpenAI
from openai import APIConnectionError
from openai import APIStatusError
from openai import AuthenticationError
from openai import RateLimitError

from .models import QueryResult
from .sql_guard import validate_sql


load_dotenv()


SCHEMA = """
invoices_clean(
    invoice_id VARCHAR,
    account_id VARCHAR,
    account_name VARCHAR,
    contact_email VARCHAR,
    region VARCHAR,
    industry VARCHAR,
    plan VARCHAR,
    billing_cycle VARCHAR,
    seats INTEGER,
    currency VARCHAR,
    amount DECIMAL,
    discount_pct DECIMAL,
    status VARCHAR,
    payment_method VARCHAR,
    signup_date DATE,
    invoice_date DATE,
    churned BOOLEAN,
    csat_score DECIMAL,
    support_tickets INTEGER,
    amount_usd DECIMAL,
    mrr_usd DECIMAL,
    dedup_conflict BOOLEAN
)
"""


BUSINESS_RULES = """
Revenue:
- paid invoices count as recognized revenue.
- pending, failed and void do not count.
- refunded rows are negative and reduce revenue.

FX:
- USD = 1.00
- EUR = 1.08
- GBP = 1.27

MRR:
- starter = 49 per seat/month
- pro = 99 per seat/month
- enterprise = 299 per seat/month
- MRR = list_price * seats * (1 - discount_pct / 100)
- annual invoices are NOT divided by 12.

Average MRR per account:
- use the latest invoice snapshot per account.
- exclude churned accounts.

Churn:
- churned_accounts / total_accounts.
- for plan comparison, use each account's latest plan snapshot.

Refunds:
- positive amount returned:
  -SUM(amount_usd WHERE status = 'refunded')

Pending/failed:
- count statuses pending or failed.
- exposed amount = SUM(amount_usd).

The cleaned table already contains canonical values.
Do not attempt to normalize raw values in SQL.
"""


SYSTEM_PROMPT = f"""
You are a careful analytics engineer for CloudNova.

Your job is to translate stakeholder questions into
read-only DuckDB SQL.

The LLM interprets the question.
DuckDB performs the calculation.

SCHEMA:
{SCHEMA}

BUSINESS RULES:
{BUSINESS_RULES}

Return ONLY valid JSON:

{{
  "sql": "SELECT ...",
  "intent": "short description",
  "assumptions": []
}}

Rules:

1. Only SELECT queries.
2. Only invoices_clean may be queried.
3. Never use INSERT, UPDATE, DELETE, DROP, ALTER, CREATE,
   COPY, ATTACH, DETACH, INSTALL or LOAD.
4. Never query external files.
5. Never invent columns.
6. Use only canonical cleaned columns.
7. Prefer explicit ordering for ranked results.
8. Use invoice_date for date filtering.
9. Use amount_usd for revenue and refund calculations.
10. Use mrr_usd for MRR calculations.
11. For account-level calculations, be explicit about
    which invoice snapshot is being used.
12. If the question cannot be answered from the data,
    return sql="" and explain why in assumptions.
"""


class QueryAgent:
    """
    Converts natural-language stakeholder questions into
    read-only DuckDB queries.

    The LLM is responsible for interpreting the question.
    DuckDB is responsible for performing the calculation.
    """

    def __init__(
        self,
        con: duckdb.DuckDBPyConnection,
        client: OpenAI | None = None,
    ):
        self.con = con

        self.model = os.getenv(
            "OPENAI_MODEL",
            "gpt-4o-mini",
        )

        self.client = client or OpenAI()

    def ask(
        self,
        question: str,
    ) -> QueryResult:
        """
        Translate a stakeholder question into SQL,
        validate it, execute it, and return the result.
        """

        question = question.strip()

        if not question:
            raise ValueError(
                "Question cannot be empty."
            )

        response = self._generate_sql(question)

        content = (
            response
            .choices[0]
            .message
            .content
        )

        if not content:
            raise ValueError(
                "The model returned an empty response."
            )

        payload = self._parse_model_response(
            content
        )

        sql = payload.get(
            "sql",
            "",
        )

        assumptions = payload.get(
            "assumptions",
            [],
        )

        intent = payload.get(
            "intent",
            "",
        )

        if not isinstance(
            assumptions,
            list,
        ):
            assumptions = [
                str(assumptions)
            ]

        if not sql:
            reason = "; ".join(
                str(item)
                for item in assumptions
            )

            raise ValueError(
                "Question is outside the "
                "supported data model."
                + (
                    f" Reason: {reason}"
                    if reason
                    else ""
                )
            )

        # Validate SQL using our application-level guardrails.
        sql = validate_sql(sql)

        # EXPLAIN catches invalid tables, columns,
        # syntax errors, and other DuckDB problems
        # before actually executing the query.
        try:
            self.con.execute(
                "EXPLAIN " + sql
            )
        except Exception as exc:
            raise ValueError(
                f"Generated SQL failed validation: {exc}"
            ) from exc

        try:
            result = self.con.execute(
                sql
            )
        except Exception as exc:
            raise ValueError(
                f"Generated SQL failed during execution: {exc}"
            ) from exc

        columns = [
            description[0]
            for description in result.description
        ]

        rows = [
            dict(
                zip(
                    columns,
                    row,
                )
            )
            for row in result.fetchall()
        ]

        answer = self._format_answer(rows)

        return QueryResult(
            answer=answer,
            sql=sql,
            intent=intent,
            assumptions=assumptions,
            rows=rows,
        )

    def _generate_sql(
        self,
        question: str,
    ):
        """
        Call OpenAI and translate the natural-language
        question into SQL.

        API failures are converted into clear application
        errors instead of allowing retry loops to hang
        the evaluation process.
        """

        try:
            return self.client.chat.completions.create(
                model=self.model,
                temperature=0,
                response_format={
                    "type": "json_object"
                },
                messages=[
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": question,
                    },
                ],
            )

        except AuthenticationError as exc:
            raise RuntimeError(
                "OpenAI authentication failed. "
                "Check OPENAI_API_KEY."
            ) from exc

        except RateLimitError as exc:
            message = str(exc)

            if (
                "insufficient_quota"
                in message
                or "credit_balance_exhausted"
                in message
            ):
                raise RuntimeError(
                    "OpenAI API credits are exhausted. "
                    "Add API credits or run the offline "
                    "evaluation mode."
                ) from exc

            raise RuntimeError(
                "OpenAI rate limit reached. "
                "Please retry later."
            ) from exc

        except APIStatusError as exc:
            raise RuntimeError(
                "OpenAI API returned an error "
                f"(HTTP {exc.status_code})."
            ) from exc

        except APIConnectionError as exc:
            raise RuntimeError(
                "Could not connect to the OpenAI API."
            ) from exc

    @staticmethod
    def _parse_model_response(
        content: str,
    ) -> dict[str, Any]:
        """
        Parse and validate the JSON returned by the model.
        """

        try:
            payload = json.loads(
                content
            )
        except json.JSONDecodeError as exc:
            raise ValueError(
                "The model returned invalid JSON."
            ) from exc

        if not isinstance(
            payload,
            dict,
        ):
            raise ValueError(
                "The model response must be a JSON object."
            )

        return payload

    @staticmethod
    def _format_answer(
        rows: list[dict],
    ) -> str:
        """
        Convert DuckDB rows into a concise answer.

        The actual computation has already happened in DuckDB.
        This function only formats the result.
        """

        if not rows:
            return "No matching records."

        # Simple aggregate such as:
        #
        # SELECT SUM(amount_usd) AS revenue
        #
        # produces one row with one column.
        if (
            len(rows) == 1
            and len(rows[0]) == 1
        ):
            value = next(
                iter(rows[0].values())
            )

            if isinstance(
                value,
                float,
            ):
                return f"{value:,.2f}"

            return str(value)

        return json.dumps(
            rows,
            default=str,
        )