# CloudNova — Forward Deployed Analytics Agent

A small production-shaped analytics system that turns a messy invoice
ledger into a trustworthy natural-language query interface.

Built for the CloudNova Forward Deployed Engineer take-home.

## What it does

CloudNova's finance team provided a dirty ~5k-row invoice export containing:

- inconsistent categories and statuses;
- mixed date formats;
- currency-formatted amounts;
- duplicates and conflicting invoice IDs;
- malformed emails;
- null fields;
- inconsistent booleans.

The system cleans and models the data according to the business rules in
`BUSINESS_CONTEXT.md`, stores the canonical dataset in DuckDB, and exposes
a natural-language → SQL query path.

The key design decision is that the LLM does **not** calculate financial
metrics.

It translates the stakeholder question into SQL.

DuckDB performs the calculation.

This makes the resulting financial answers deterministic and auditable.

---

# Quick start

## Requirements

- Python 3.11+
- pip
- OpenAI API key only for live LLM evaluation

## Setup

```bash
git clone https://github.com/ajayKomirishetty/cloudnova-fde.git
cd cloudnova-fde

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

Create .env from the example:

cp .env.example .env

For live LLM execution, set:

OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-4o-mini

Never commit .env.

Run the deterministic evaluation

The recommended first command is:

python -m evals.run_evals

This does not require an OpenAI API key.

It loads the raw CSV, runs the cleaning pipeline, calculates deterministic
ground truth, and evaluates the stakeholder cases.

Example:

CloudNova offline evaluation
============================
Mode: deterministic / no LLM

Raw rows: 5125
Clean rows: 5000
Exact duplicates removed: 82
Conflicting invoice IDs: 16

✓ revenue_2024
✓ avg_mrr_region
✓ refunds
✓ churn
✓ top5
✓ pending_failed
✓ expected_sql_guard (mutation rejected)
✓ expected_failure (unsupported question documented)

8/8 offline checks passed
Offline evaluation passed.

Run the application
python -m app

The application provides the natural-language query interface over the
cleaned CloudNova dataset.

Run the live LLM evaluation
python -m evals.run_evals --live

This requires:

OPENAI_API_KEY

and available API credits.

The live evaluator:

Question
   ↓
OpenAI
   ↓
SQL
   ↓
SQL guard
   ↓
DuckDB
   ↓
Result
   ↓
Expected-answer comparison

If API credits are unavailable, the deterministic evaluation remains
fully runnable.

What the system answers

The evaluation is based on stakeholder questions from
BUSINESS_CONTEXT.md.

Revenue

What was our total recognized revenue in USD for paid invoices in 2024?

Expected:

$32,686,371.05
Regional MRR

Which region has the highest average MRR per account?

Expected:

APAC
Refunds

How much have we given back in refunds?

Expected:

$8,925,163.77
Churn

What's the churn rate among Enterprise accounts vs Starter?

Expected:

Enterprise: 21.92%
Starter: 18.81%
Top accounts

List the top 5 accounts by revenue, and flag any with CSAT <= 2.

Expected accounts:

ACC-7509
ACC-1420
ACC-9946
ACC-1196
ACC-5211
Pending / failed

How many invoices are stuck in pending/failed and what's the exposed $?

Expected:

894 invoices
$28,983,255.81 exposed
Architecture
Raw CSV
   │
   ▼
Cleaning / normalization
   │
   ▼
invoices_clean
   │
   ▼
DuckDB
   │
   ├──────────────► Deterministic evaluation
   │
   ▼
Natural-language query agent
   │
   ▼
LLM: question → SQL
   │
   ▼
SQL guard
   │
   ▼
DuckDB
   │
   ▼
Answer + SQL + assumptions

See docs/architecture.md.

Data modeling

The cleaned dataset is defined in:

specs/data_model.md

Business rules are defined in:

specs/business_rules.md

The evaluation contract is defined in:

specs/evaluation.md

The specification was written before implementing the transformation
logic and was used as the implementation contract.

Business rules
Recognized revenue

Only:

status = paid

counts as recognized revenue.

Pending, failed, and void invoices are excluded.

Refunded invoices are negative and reduce revenue.

FX
USD = 1.00
EUR = 1.08
GBP = 1.27
MRR
list_price × seats × (1 - discount_pct / 100)

Prices:

Starter    $49
Pro        $99
Enterprise $299

Annual invoices are not divided by 12.

Account snapshots

Account-level metrics use the latest invoice snapshot per account.

Why Track B?

I chose the spec-driven data pipeline + query agent track rather than pure
RAG because the core stakeholder questions are aggregation-heavy.

Questions such as:

What was recognized revenue in 2024?

require deterministic filtering, currency normalization, and aggregation.

A semantic vector search system is useful for retrieving contextual
records, but it is not the right primitive for financial aggregation.

The chosen architecture therefore uses:

pandas for cleaning/transformation;
DuckDB for analytical queries;
an LLM for natural-language → SQL;
SQL guardrails for safety;
deterministic evaluation for correctness.
Evaluation and correctness

The most important evaluation principle is:

SQL execution success does not imply business correctness.

The evaluator maintains deterministic ground truth from the cleaned
dataset.

The live agent is compared against those results.

This catches errors such as:

SELECT SUM(amount_usd)
FROM invoices_clean;

which is valid SQL but incorrect for recognized revenue because it does not
filter to paid invoices.

Data quality

The provided dataset contains 5,125 raw rows.

The current cleaning pipeline produces:

Raw rows:                 5,125
Clean rows:               5,000
Exact duplicates removed:    82
Conflicting invoice IDs:    16

Conflicting invoice IDs are tracked rather than silently ignored.

SQL safety

Generated SQL is validated before execution.

The query agent is restricted to:

SELECT

queries against:

invoices_clean

Mutation statements are rejected.

The system also runs:

EXPLAIN <generated SQL>

before executing the query.

Known limitations

This is intentionally a narrow one-hour implementation.

Ambiguous dates

Some source dates are genuinely ambiguous.

The pipeline uses a deterministic documented parsing policy, but a real
production system should preserve source provenance and potentially route
ambiguous records for human review.

Conflicting invoice IDs

The exercise contains near-duplicate records where systems disagree.

The current pipeline applies a deterministic winner and exposes conflict
statistics.

A production implementation should ideally retain all source records and
introduce source-system lineage plus a reconciliation workflow.

LLM-generated SQL

The LLM can still misunderstand ambiguous natural-language questions.

SQL validation prevents unsafe execution but does not guarantee business
correctness.

This is why deterministic evaluation is part of the architecture.

Unsupported questions

The invoice dataset cannot answer questions involving information it does
not contain.

For example:

Which customer will increase revenue next quarter based on product
roadmap changes?

There is no roadmap or future bookings data.

The correct behavior is to refuse rather than hallucinate.

API availability

The live path depends on OpenAI API availability and account credits.

The offline evaluator does not.

Production hardening

The submission includes SQL validation as the primary hardening measure.

The system:

restricts generated queries to the known dataset;
rejects mutation statements;
validates SQL before execution;
runs EXPLAIN before executing;
separates LLM interpretation from deterministic computation;
provides deterministic offline evaluation.
AI-assisted development

AI was used deliberately as an implementation accelerator rather than as
the source of business truth.

The workflow was:

Customer briefing
      ↓
Written specification
      ↓
AI-generated implementation
      ↓
Deterministic evaluation
      ↓
Review / corrections
      ↓
Focused commits

The AI instructions are captured in:

CLAUDE.md

The important constraint was that business rules came from the customer
briefing and specification rather than being invented by the model.

What I would do with another day
1. Stronger data lineage

Retain raw records and source-system metadata rather than only the
canonical row.

2. Better reconciliation

Introduce an explicit invoice reconciliation table for conflicting
invoice IDs rather than selecting a winner during cleaning.

3. Query semantic layer

Create reusable SQL definitions for metrics such as:

recognized revenue;
MRR;
churn;
refund amount.

This would reduce the amount of business logic the LLM needs to reproduce.

4. Better query evaluation

Add paraphrases for each stakeholder question and test SQL semantic
equivalence rather than relying only on result equality.

5. Observability

Measure:

query latency;
LLM latency;
token usage;
SQL execution time;
validation failures;
unsupported questions.
6. Production deployment

Package the service in Docker and deploy behind an authenticated API.

Repository structure
cloudnova-fde/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models.py
│   ├── pipeline.py
│   ├── query_agent.py
│   └── sql_guard.py
│
├── data/
│   └── cloudnova_invoices.csv
│
├── docs/
│   └── architecture.md
│
├── evals/
│   ├── cases.json
│   └── run_evals.py
│
├── specs/
│   ├── data_model.md
│   ├── business_rules.md
│   └── evaluation.md
│
├── .claude/
├── CLAUDE.md
├── .env.example
├── .gitignore
├── BUSINESS_CONTEXT.md
├── README.md
└── requirements.txt
Demo

For a three-minute walkthrough:

Show BUSINESS_CONTEXT.md.
Show specs/business_rules.md.
Run:
python -m evals.run_evals
Show the 9/9 deterministic checks.
Open app/query_agent.py.
Explain the separation between LLM interpretation and DuckDB
computation.
Show the SQL guard.
Run the live application if API credits are available.
Show the generated SQL and result.
Finish with the known limitations.

---

# 5. Production-hardening touch

You **already have one**:

```text
SQL guard + EXPLAIN validation

That's actually a better differentiator than adding Docker just for the sake of checking the bonus box.

But let's make it explicit in the code.

I want you to inspect your current:

app/sql_guard.py

If it's already doing the following:

only SELECT;
only invoices_clean;
rejects DELETE/UPDATE/DROP/etc.;
rejects multiple statements;

then keep it.

If not, replace it with this:

from __future__ import annotations

import re


FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "COPY",
    "ATTACH",
    "DETACH",
    "INSTALL",
    "LOAD",
    "TRUNCATE",
    "REPLACE",
}


def validate_sql(sql: str) -> str:
    """
    Validate that generated SQL is a single read-only query
    against the canonical CloudNova dataset.
    """

    if not sql or not sql.strip():
        raise ValueError(
            "SQL query cannot be empty."
        )

    sql = sql.strip()

    # Remove one optional trailing semicolon.
    sql = sql.rstrip(";").strip()

    if not sql:
        raise ValueError(
            "SQL query cannot be empty."
        )

    # Prevent multiple statements.
    if ";" in sql:
        raise ValueError(
            "Multiple SQL statements are not allowed."
        )

    normalized = re.sub(
        r"\s+",
        " ",
        sql.upper(),
    ).strip()

    # Query must begin with SELECT or WITH.
    if not (
        normalized.startswith("SELECT ")
        or normalized.startswith("WITH ")
    ):
        raise ValueError(
            "Only SELECT queries are allowed."
        )

    # Reject dangerous SQL operations.
    for keyword in FORBIDDEN_KEYWORDS:

        pattern = rf"\b{keyword}\b"

        if re.search(
            pattern,
            normalized,
        ):
            raise ValueError(
                f"Forbidden SQL operation: {keyword}"
            )

    # The query must reference the canonical table.
    if "INVOICES_CLEAN" not in normalized:
        raise ValueError(
            "Queries may only reference invoices_clean."
        )

    return sql
Why this is a good production touch

You can explain it in the interview:

"I don't treat an LLM-generated query as trusted code. I put a deterministic validation layer between the model and the database. The guard restricts the statement type and accessible table, and DuckDB EXPLAIN validates the query against the actual schema before execution."

That's a very good FDE/AI-engineering answer.

6. Git history

Don't fake history.

The assignment specifically says:

"Include a git history that reflects the real build."

You've already made one commit, so from here make small truthful commits.

First:

git status

Then after adding the files above:

git add CLAUDE.md specs docs/architecture.md README.md app/sql_guard.py
git commit -m "Document specs architecture and AI workflow"

Then verify:

git log --oneline --decorate -10

I'd aim for history roughly like:

abc1234 Document specs architecture and AI workflow
def5678 Add deterministic stakeholder evaluation cases
ghi9012 Add deterministic CloudNova evaluation harness
jkl3456 Add SQL query agent
mno7890 Implement CloudNova data cleaning pipeline

Do not create fake old timestamps or fake commits.

Your actual history is more credible.

Then:

git status

should eventually say:

nothing to commit, working tree clean
7. Loom walkthrough

Keep this around 3–4 minutes. Don't make it a long coding session.

0:00–0:30 — Problem

Say:

"This is my CloudNova Forward Deployed Engineer take-home. I chose Track B because the stakeholder questions are primarily analytical aggregation questions rather than document retrieval."

Then show:

BUSINESS_CONTEXT.md

Say:

"The first thing I did was turn the customer briefing into explicit data and business-rule specifications rather than letting the implementation define the rules."

0:30–1:10 — Spec

Open:

specs/data_model.md
specs/business_rules.md

Say:

"The important rules are recognized revenue being paid invoices, fixed FX conversion, plan-based MRR, latest-account snapshots for account-level metrics, and explicit treatment of refunds and conflicting invoice records."

Point out:

MRR = list price × seats × (1 - discount)

and:

"Annual invoices aren't divided by twelve because the business definition says annual billing maps to the same underlying monthly MRR."

1:10–1:45 — Pipeline

Run:

python -m evals.run_evals

Show:

Raw rows: 5125
Clean rows: 5000
Exact duplicates removed: 82
Conflicting invoice IDs: 16

9/9 offline checks passed

Say:

"This is deliberately deterministic and doesn't require an LLM. These calculations provide my ground truth."

That's an important point.

1:45–2:30 — Architecture

Open:

docs/architecture.md

Say:

"The LLM is not the source of truth. It translates natural language into SQL. The SQL goes through a deterministic guard and then executes against DuckDB."

Then show:

Question
 ↓
LLM
 ↓
SQL guard
 ↓
DuckDB
 ↓
Answer

Say:

"This separation means the model doesn't get to hallucinate a revenue calculation."

2:30–3:00 — Evaluation

Open:

evals/cases.json

Say:

"The evaluation cases come directly from the stakeholder questions. I also included an expected failure where the dataset doesn't contain enough information to answer the question."

Show:

Which customer will increase revenue next quarter
based on product roadmap changes?

Say:

"The correct behavior is to refuse rather than invent an answer."

3:00–3:30 — Production instincts

Open:

app/sql_guard.py

Say:

"For hardening, I added a SQL guard. Generated SQL can only be read-only and target the canonical dataset. I also validate it with DuckDB EXPLAIN before execution."

Then mention:

"If I had another day, I'd add source-system lineage, a proper reconciliation workflow for conflicting invoices, a semantic metric layer, and observability around LLM and query latency."

3:30–3:45 — Close

Say:

"The main design principle was to keep the probabilistic part small. The LLM handles language interpretation, while data cleaning, business logic, computation, validation, and evaluation remain deterministic and auditable."

Stop there.

That is a strong ending.

One thing I would NOT do

Don't spend the remaining time adding:

Chroma
FAISS
LangChain
React
FastAPI
Kubernetes
a fancy UI
a multi-agent architecture

The exercise explicitly rewards scope control.

Your current Track B architecture is much more defensible:

             SPEC
              │
              ▼
        CLEANING PIPELINE
              │
              ▼
        CANONICAL DATA
              │
              ▼
            DUCKDB
              ▲
              │
         SQL GUARD
              ▲
              │
       LLM → SQL
              ▲
              │
        USER QUESTION


       DETERMINISTIC
          EVALS
              │
              ▼
         GROUND TRUTH