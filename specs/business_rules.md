# CloudNova Business Rules Specification

## Revenue

Recognized revenue consists only of invoices whose canonical status is:

`paid`

The following statuses do not count as recognized revenue:

- pending
- failed
- void

Refunded invoices contain negative amounts and reduce revenue.

Revenue comparisons and aggregations must use `amount_usd`.

---

## FX

Fixed exchange rates supplied by the customer briefing:

| Currency | USD rate |
|---|---:|
| USD | 1.00 |
| EUR | 1.08 |
| GBP | 1.27 |

The exercise intentionally uses fixed rates rather than historical FX.

---

## MRR

List price per seat per month:

| Plan | Price |
|---|---:|
| Starter | $49 |
| Pro | $99 |
| Enterprise | $299 |

MRR:

```text
list_price × seats × (1 - discount_pct / 100)