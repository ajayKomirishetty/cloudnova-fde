# CloudNova Clean Data Model

## invoices_clean

| Column | Type | Nullable | Rules |
|---|---|---:|---|
| invoice_id | VARCHAR | No | Unique after deduplication |
| account_id | VARCHAR | No | Customer account identifier |
| account_name | VARCHAR | No | Trimmed |
| contact_email | VARCHAR | Yes | `_at_` repaired; invalid values become null |
| region | VARCHAR | Yes | NA/EMEA/APAC/LATAM |
| industry | VARCHAR | Yes | Trimmed |
| plan | VARCHAR | No | starter/pro/enterprise |
| billing_cycle | VARCHAR | No | monthly/annual |
| seats | INTEGER | No | > 0 |
| currency | VARCHAR | No | USD/EUR/GBP |
| amount | DECIMAL | No | Parsed numeric invoice amount |
| discount_pct | DECIMAL | No | 0–100 |
| status | VARCHAR | No | paid/pending/failed/refunded/void |
| payment_method | VARCHAR | Yes | credit_card/ach/wire/invoice |
| signup_date | DATE | No | Parsed date |
| invoice_date | DATE | No | Parsed date |
| churned | BOOLEAN | No | Canonical boolean |
| csat_score | DECIMAL | Yes | 1–5 |
| support_tickets | INTEGER | No | >= 0 |
| amount_usd | DECIMAL | No | amount × fixed FX rate |
| mrr_usd | DECIMAL | No | list price × seats × discount |
| dedup_conflict | BOOLEAN | No | Conflicting invoice ID indicator |

## Plan normalization

| Raw value | Canonical |
|---|---|
| starter | starter |
| start | starter |
| tier 1 | starter |
| pro | pro |
| professional | pro |
| tier 2 | pro |
| enterprise | enterprise |
| ent | enterprise |
| tier 3 | enterprise |

## Status normalization

| Raw value | Canonical |
|---|---|
| paid | paid |
| complete | paid |
| completed | paid |
| success | paid |
| pending | pending |
| in_review | pending |
| awaiting | pending |
| failed | failed |
| declined | failed |
| error | failed |
| refunded | refunded |
| refund | refunded |
| charged_back | refunded |
| void | void |
| cancelled | void |
| canceled | void |

## Billing cycle

- monthly → monthly
- annual → annual
- annually → annual
- yearly → annual

## Boolean

True:

- true
- TRUE
- Yes
- 1
- Y

False:

- false
- FALSE
- No
- 0
- N