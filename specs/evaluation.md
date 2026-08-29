# CloudNova Evaluation Specification

## Goal

Evaluate whether the system produces correct business answers, not merely
syntactically valid SQL.

The deterministic data pipeline is the ground truth.

The LLM-backed query agent is evaluated against that ground truth.

---

## Evaluation cases

The evaluation is seeded from stakeholder questions supplied in
`BUSINESS_CONTEXT.md`.

### Case 1 — Revenue

Question:

> What was our total recognized revenue in USD for paid invoices in 2024?

Expected:

```text
32,686,371.05 USD