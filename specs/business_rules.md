# CloudNova Business Rules

## Revenue

Recognized revenue is based on normalized payment status.

- `paid` contributes its USD invoice amount.
- `refunded` has a negative amount and nets against revenue when computing net revenue.
- `pending`, `failed`, and `void` do not contribute revenue.

For the stakeholder question explicitly asking for paid invoices in 2024, use only:

- `status = 'paid'`
- `invoice_date` within calendar year 2024.

## FX

Fixed exercise rates:

- USD → USD: 1.00
- EUR → USD: 1.08
- GBP → USD: 1.27

Formula:

amount_usd = amount × fx_rate

## MRR

List price per seat per month:

- Starter: $49
- Pro: $99
- Enterprise: $299

Formula:

mrr_usd =
    list_price(plan)
    × seats
    × (1 - discount_pct / 100)

Annual billing does not change the MRR formula.

Annual invoices must not be divided by 12 when deriving MRR.

## Average MRR per account

The ledger does not contain a separate subscription-history table.

Therefore, for current account-level MRR:

1. Select the latest invoice snapshot for each account.
2. Exclude accounts marked as churned.
3. Calculate the average of `mrr_usd` by region.

This is an explicit modeling assumption.

## Churn

Churn rate is:

churned_accounts / total_accounts

For plan comparisons:

1. Select each account's latest invoice snapshot.
2. Use the latest plan.
3. Calculate the rate independently for each plan.

## Refunds

"How much have we given back in refunds?" means the positive USD value of refunded invoices.

Formula:

refunds_usd = -SUM(amount_usd WHERE status = 'refunded')

## Pending / failed exposure

Count invoices whose canonical status is:

- `pending`
- `failed`

Exposed dollars are the sum of their USD invoice amounts.

## Deduplication

The source contains:

- exact duplicate rows
- repeated invoice IDs
- conflicting records for some invoice IDs.

Exact duplicates are removed.

For remaining conflicting invoice IDs, the exercise does not provide source-system timestamps or source-system priority.

Therefore the exercise uses deterministic status precedence:

refunded > paid > pending > failed > void

Conflicting invoice IDs are also recorded in an audit artifact.

In production, this precedence should be validated with the finance/data owner.