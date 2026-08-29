import pandas as pd

from app.pipeline import clean_dataframe


def test_normalization_and_amount():

    raw = pd.DataFrame(
        [
            {
                "invoice_id": "x",
                "account_id": "a",
                "account_name": "A",
                "contact_email": "billing_at_a.com",
                "region": "NA",
                "industry": "Tech",
                "plan": "Tier 2",
                "billing_cycle": "yearly",
                "seats": 10,
                "currency": "EUR",
                "amount": "€1,200.00",
                "discount_pct": 10,
                "status": "Complete",
                "payment_method": "Credit Card",
                "signup_date": "2024/01/02",
                "invoice_date": "03-02-2024",
                "churned": "Y",
                "csat_score": 4,
                "support_tickets": 2,
            }
        ]
    )

    cleaned, _, _ = clean_dataframe(
        raw
    )

    row = cleaned.iloc[0]

    assert row.plan == "pro"
    assert row.billing_cycle == "annual"
    assert row.status == "paid"
    assert bool(row.churned) is True

    assert row.amount == 1200
    assert row.amount_usd == 1296
    assert row.mrr_usd == 891

    assert (
        row.contact_email
        == "billing@a.com"
    )


def test_conflicting_status_uses_precedence():

    base = {
        "invoice_id": "x",
        "account_id": "a",
        "account_name": "A",
        "contact_email": "a@a.com",
        "region": "NA",
        "industry": "Tech",
        "plan": "starter",
        "billing_cycle": "monthly",
        "seats": 10,
        "currency": "USD",
        "amount": "490",
        "discount_pct": 0,
        "payment_method": "ach",
        "signup_date": "2024-01-01",
        "invoice_date": "2024-01-01",
        "churned": "N",
        "csat_score": 4,
        "support_tickets": 0,
    }

    raw = pd.DataFrame(
        [
            {
                **base,
                "status": "pending",
            },
            {
                **base,
                "status": "paid",
            },
        ]
    )

    cleaned, audit, _ = clean_dataframe(
        raw
    )

    assert len(cleaned) == 1
    assert cleaned.iloc[0].status == "paid"
    assert (
        bool(
            cleaned.iloc[0].dedup_conflict
        )
        is True
    )