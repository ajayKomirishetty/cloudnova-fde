# CloudNova FDE Assessment — Track B

## What it does

CloudNova's finance team has a dirty invoice ledger and wants
to ask revenue/customer questions in natural language.

This system:

1. cleans and normalizes the source ledger;
2. derives deterministic business metrics;
3. stores the canonical model in DuckDB;
4. translates stakeholder questions into SQL using an LLM;
5. validates the generated SQL;
6. executes it deterministically;
7. returns the answer and generated SQL.

## Core design principle

The LLM interprets the question.

DuckDB performs the calculation.

This prevents the LLM from being the source of truth for
financial arithmetic.

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env

python -m app