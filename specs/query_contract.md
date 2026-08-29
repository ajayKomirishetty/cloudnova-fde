# Natural Language → SQL Contract

## Purpose

Translate a stakeholder question into a read-only analytical SQL query.

The LLM is responsible for interpreting the question.

The database is responsible for calculating the result.

## Input

Plain-English stakeholder question.

Example:

"What was our total recognized revenue in USD for paid invoices in 2024?"

## Output

The LLM must return JSON:

{
  "sql": "SELECT ...",
  "intent": "...",
  "assumptions": []
}

## Allowed table

Only:

invoices_clean

may be queried.

## Allowed operations

Only SELECT queries are allowed.

The following are prohibited:

- INSERT
- UPDATE
- DELETE
- DROP
- ALTER
- CREATE
- COPY
- ATTACH
- DETACH
- INSTALL
- LOAD
- PRAGMA
- multiple statements

## Business semantics

The prompt supplied to the LLM must contain:

- revenue rules
- refund rules
- MRR rules
- churn rules
- FX rules
- account snapshot assumptions.

## Important design principle

The LLM must not calculate financial totals itself.

It should generate SQL that performs the calculation over the cleaned data.

## Provenance

The response should include:

1. answer
2. generated SQL
3. assumptions
4. result rows where appropriate.

For aggregate queries, the SQL itself provides reproducible provenance.

For list queries, result rows should include identifiers such as account_id.