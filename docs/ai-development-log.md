# AI Development Log

## Prompt 1 — Requirement analysis

Read BUSINESS_CONTEXT.md and inspect the raw invoice CSV.

Do not write application code.

Identify:

- data-quality issues
- duplicate patterns
- date ambiguity
- business metrics
- questions requiring deterministic aggregation.

Propose the smallest architecture suitable for a one-hour
Forward Deployed Engineer exercise.

### Human decision

Selected Track B because the stakeholder questions are
aggregation-heavy and require deterministic financial calculations.

---

## Prompt 2 — Specification

Convert the business briefing and observed data characteristics
into explicit specifications for:

- schema
- normalization
- dates
- amounts
- FX
- MRR
- churn
- deduplication
- SQL safety
- evaluation.

Separate source facts from implementation assumptions.

### Human review

Conflicting invoice IDs lack source-system timestamps or
source priority.

Therefore conflicts must be surfaced in an audit artifact.

---

## Prompt 3 — Data pipeline

Implement the cleaning pipeline from the specification.

Do not add business rules that are not in the specification.

Add validation for:

- categories
- dates
- amounts
- booleans
- seats
- discounts
- CSAT
- support tickets
- duplicate invoice IDs.

---

## Prompt 4 — NL→SQL

Implement a narrow natural-language-to-SQL layer.

The LLM must:

- receive the canonical schema
- receive business rules
- return structured JSON
- generate SELECT-only SQL.

The application must validate generated SQL before execution.

---

## Prompt 5 — Evaluation

Create deterministic ground truth from the cleaned dataset.

Add stakeholder questions from BUSINESS_CONTEXT.md.

Include at least one unsupported question.

Do not change expected results merely to make tests pass.

---

## Human review principles

- AI-generated code is reviewed before acceptance.
- Financial logic is deterministic.
- Security boundaries are explicit.
- Infrastructure is intentionally minimal.
- Assumptions are documented.
- Evaluation is separate from LLM generation.