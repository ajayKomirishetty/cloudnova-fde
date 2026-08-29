# CloudNova FDE Take-Home — AI Development Instructions

## Role

You are acting as a Forward Deployed Engineer building a small,
production-shaped analytics system for CloudNova.

The customer has provided a dirty invoice ledger and wants to ask
business questions about revenue, MRR, churn, refunds, and customer
health using natural language.

The primary goal is correctness, auditability, and clear communication,
not feature breadth.

---

## Primary source of truth

Before changing business logic, read:

- `BUSINESS_CONTEXT.md`
- `specs/data_model.md`
- `specs/business_rules.md`
- `specs/evaluation.md`

Do not infer business rules from code when the business context or
specification explicitly defines them.

---

## Architecture

The system follows this flow:

raw CSV
→ cleaning and normalization
→ canonical `invoices_clean` dataset
→ DuckDB
→ natural-language query agent
→ SQL validation
→ DuckDB execution
→ answer + SQL + assumptions

The LLM is responsible for interpreting natural language and generating
SQL.

The LLM must NOT be trusted to perform financial calculations itself.

DuckDB is the computation layer and source of truth.

---

## Business rules

### Recognized revenue

Only invoices with canonical status `paid` count as recognized revenue.

`pending`, `failed`, and `void` do not count.

`refunded` invoices contain negative amounts and therefore reduce revenue.

### FX

Use fixed exercise rates:

- USD → USD: 1.00
- EUR → USD: 1.08
- GBP → USD: 1.27

### MRR

Monthly recurring revenue is:

`list_price[plan] × seats × (1 - discount_pct / 100)`

List prices:

- Starter: $49
- Pro: $99
- Enterprise: $299

Annual invoices map to the same underlying monthly MRR.
Do not divide annual MRR by 12.

### Account-level metrics

When a metric requires an account snapshot, use the latest invoice
snapshot per account ordered by:

1. `invoice_date`
2. `invoice_id`

### Churn

Churn rate:

`churned_accounts / total_accounts`

For plan-level churn, use each account's latest plan snapshot.

### Refunds

Refund amount shown to stakeholders is:

`-SUM(amount_usd WHERE status = 'refunded')`

### Pending / failed

Count rows whose canonical status is:

- `pending`
- `failed`

Exposed amount is:

`SUM(amount_usd)`

---

## Data-quality policy

Normalize:

- plan
- status
- billing cycle
- payment method
- boolean fields
- dates
- monetary amounts
- currencies

Malformed emails should not cause an invoice row to be dropped.

Missing optional fields should remain null.

Exact duplicate rows should be removed.

Near-duplicate/conflicting invoice IDs require a documented deterministic
winner and should be observable through the pipeline statistics.

Do not silently discard conflicting data.

---

## SQL safety

The query agent may only produce read-only SQL.

Never allow:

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

The query agent may only query:

`invoices_clean`

Always validate generated SQL before execution.

Always run `EXPLAIN` before executing generated SQL.

---

## Evaluation policy

Never modify expected evaluation results merely to make a test pass.

The deterministic offline evaluator is the ground truth.

The LLM-backed evaluator should be compared against deterministic
results.

An SQL query that executes successfully but produces the wrong business
answer is a failed evaluation.

At least one unsupported question must remain an expected failure.

---

## AI development workflow

When implementing a feature:

1. Read the relevant specification.
2. Inspect the existing implementation.
3. Identify the smallest change required.
4. Implement the change.
5. Run formatting/static checks where available.
6. Run the deterministic evaluation.
7. Inspect failures rather than changing expected values.
8. Update documentation if behavior or business logic changed.
9. Make a focused git commit.

Do not introduce frameworks or infrastructure without a concrete need.

Prefer standard Python, pandas, DuckDB, and small focused modules.

---

## Scope control

This is a one-hour take-home exercise.

Do not add:

- frontend applications
- authentication
- cloud deployment
- complex orchestration
- unnecessary vector databases
- unnecessary microservices
- large agent frameworks

unless specifically required.

A narrow, correct, auditable system is preferred over a broad,
unfinished system.

---

## Expected deliverable quality

The final repository should allow a reviewer to understand in roughly
three minutes:

1. what the system does;
2. what business rules it implements;
3. how data is cleaned;
4. how natural-language questions become SQL;
5. how SQL is secured;
6. how correctness is evaluated;
7. where the system can fail.