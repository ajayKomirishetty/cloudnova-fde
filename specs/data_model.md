# CloudNova Clean Data Model Specification

## Purpose

Transform the raw CloudNova invoice export into a deterministic,
analytics-ready dataset named `invoices_clean`.

The cleaned dataset is the only dataset exposed to the natural-language
query agent.

---

## Canonical schema

| Column | Type | Nullable | Description |
|---|---|---:|---|
| invoice_id | VARCHAR | no | Invoice identifier |
| account_id | VARCHAR | no | Customer account identifier |
| account_name | VARCHAR | yes | Customer account name |
| contact_email | VARCHAR | yes | Billing contact |
| region | VARCHAR | yes | Canonical region |
| industry | VARCHAR | yes | Customer industry |
| plan | VARCHAR | yes | starter/pro/enterprise |
| billing_cycle | VARCHAR | yes | monthly/annual |
| seats | INTEGER | yes | Licensed seats |
| currency | VARCHAR | yes | USD/EUR/GBP |
| amount | DECIMAL | yes | Original invoice amount |
| discount_pct | DECIMAL | yes | Discount percentage |
| status | VARCHAR | yes | Canonical payment status |
| payment_method | VARCHAR | yes | Canonical payment method |
| signup_date | DATE | yes | Account signup date |
| invoice_date | DATE | no | Invoice issue date |
| churned | BOOLEAN | yes | Whether account has churned |
| csat_score | DECIMAL | yes | Latest CSAT score |
| support_tickets | INTEGER | yes | Support tickets |
| amount_usd | DECIMAL | yes | Invoice amount normalized to USD |
| mrr_usd | DECIMAL | yes | Derived monthly recurring revenue |
| dedup_conflict | BOOLEAN | no | Whether invoice_id had conflicting records |

---

## Normalization

### Plan

Map dirty values to:

- `starter`
- `pro`
- `enterprise`

Examples:

- Starter → `starter`
- starter → `starter`
- Pro → `pro`
- PRO → `pro`
- Professional → `pro`
- Tier 2 → `pro`
- Enterprise → `enterprise`

Unknown values remain null and are observable in pipeline statistics.

### Status

Map to:

- `paid`
- `pending`
- `failed`
- `refunded`
- `void`

Examples:

- Paid / PAID / Complete / completed / success → `paid`
- Pending / PENDING / in_review / awaiting → `pending`
- Failed / declined / error → `failed`
- Refunded / REFUND / charged_back → `refunded`
- Void / cancelled / canceled → `void`

### Billing cycle

Map to:

- `monthly`
- `annual`

Examples:

- monthly → `monthly`
- Annual / annually / yearly → `annual`

### Boolean

Map values such as:

- true / TRUE / Yes / 1 / Y → `true`
- false / FALSE / No / 0 / N → `false`

---

## Dates

The pipeline accepts the known formats:

- `YYYY-MM-DD`
- `MM/DD/YYYY`
- `YYYY/MM/DD`
- `Mon D YYYY`
- ambiguous hyphenated dates

For ambiguous `DD-MM-YYYY` / `MM-DD-YYYY` style values, the pipeline
uses the documented parsing policy in the implementation.

The parsing policy must be deterministic and must not depend on the
machine locale.

---

## Amounts

Amounts may contain:

- currency symbols
- thousands separators
- explicit currency suffixes
- integer strings
- negative refund values

Examples:

- `$4,900.00` → `4900.00`
- `31432` → `31432.00`
- `1,200.00 EUR` → `1200.00`

The original currency is preserved in `currency`.

`amount_usd` is derived using the fixed exercise FX rates.

---

## Deduplication

### Exact duplicates

Rows that are identical across all source columns are removed.

### Conflicting invoice IDs

Multiple rows sharing an `invoice_id` but differing in relevant fields
are treated as conflicting records.

The pipeline applies one deterministic winner and records that the
invoice had a conflict using:

`dedup_conflict = true`

The conflict count is exposed in pipeline statistics.

This prevents silent data loss and makes the cleaning decision auditable.

---

## Missing data

The following fields may legitimately be null:

- contact_email
- industry
- csat_score
- payment_method

Missing optional fields must not cause the invoice to be discarded.

Malformed emails are retained as data-quality issues rather than
causing the invoice row to be dropped.

---

## Derived fields

### amount_usd

```text
amount × FX[currency]