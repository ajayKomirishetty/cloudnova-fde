from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

load_dotenv()


from app.pipeline import (
    DEFAULT_CSV,
    build_database,
    clean_dataframe,
)
from app.sql_guard import validate_sql


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CASES_FILE = PROJECT_ROOT / "evals" / "cases.json"


def close(
    actual,
    expected,
    tolerance=0.01,
):
    """
    Compare numeric values with a small tolerance.

    This is useful for currency and percentage calculations
    where floating-point representation can differ slightly.
    """
    try:
        return math.isclose(
            float(actual),
            float(expected),
            abs_tol=tolerance,
        )
    except (TypeError, ValueError):
        return False


def latest_account_snapshot(
    cleaned: pd.DataFrame,
) -> pd.DataFrame:
    """
    Return one latest invoice snapshot per account.

    The business context defines account-level metrics such
    as MRR and churn using the latest account snapshot.
    """

    return (
        cleaned
        .sort_values(
            [
                "account_id",
                "invoice_date",
                "invoice_id",
            ]
        )
        .groupby(
            "account_id",
            as_index=False,
        )
        .tail(1)
    )


def calculate_offline_metrics(
    cleaned: pd.DataFrame,
) -> dict:
    """
    Calculate the stakeholder metrics directly from the
    cleaned dataframe.

    These calculations deliberately do NOT use an LLM.

    This gives us a deterministic ground truth against which
    the NL→SQL agent can eventually be evaluated.
    """

    # ---------------------------------------------------------
    # 1. Recognized revenue in 2024
    # ---------------------------------------------------------

    paid_2024 = cleaned[
        (cleaned["status"] == "paid")
        & (
            pd.to_datetime(
                cleaned["invoice_date"]
            ).dt.year
            == 2024
        )
    ]

    recognized_revenue_2024 = (
        paid_2024["amount_usd"].sum()
    )

    # ---------------------------------------------------------
    # 2. Refunds
    # ---------------------------------------------------------

    refunded = cleaned[
        cleaned["status"] == "refunded"
    ]

    refunds = -refunded[
        "amount_usd"
    ].sum()

    # ---------------------------------------------------------
    # 3. Pending / failed
    # ---------------------------------------------------------

    pending_failed = cleaned[
        cleaned["status"].isin(
            [
                "pending",
                "failed",
            ]
        )
    ]

    pending_failed_count = len(
        pending_failed
    )

    pending_failed_exposure = (
        pending_failed["amount_usd"].sum()
    )

    # ---------------------------------------------------------
    # 4. Latest account snapshots
    # ---------------------------------------------------------

    latest = latest_account_snapshot(
        cleaned
    )

    # ---------------------------------------------------------
    # 5. Average MRR per region
    #
    # Only active accounts are included.
    # ---------------------------------------------------------

    active = latest[
        (~latest["churned"])
        & latest["region"].notna()
    ]

    avg_mrr_by_region = (
        active
        .groupby("region")["mrr_usd"]
        .mean()
        .sort_values(
            ascending=False
        )
    )

    highest_avg_mrr_region = (
        avg_mrr_by_region.index[0]
        if not avg_mrr_by_region.empty
        else None
    )

    # ---------------------------------------------------------
    # 6. Churn by plan
    #
    # Use the latest plan snapshot per account.
    # ---------------------------------------------------------

    plan_accounts = latest[
        latest["plan"].isin(
            [
                "enterprise",
                "starter",
            ]
        )
    ]

    churn_rates = (
        plan_accounts
        .groupby("plan")["churned"]
        .mean()
    )

    enterprise_churn = churn_rates.get(
        "enterprise"
    )

    starter_churn = churn_rates.get(
        "starter"
    )

    # ---------------------------------------------------------
    # 7. Top five accounts by revenue
    #
    # Revenue is paid + refunded because refunds are negative
    # and therefore net against recognized revenue.
    # ---------------------------------------------------------

    account_revenue = (
        cleaned[
            cleaned["status"].isin(
                [
                    "paid",
                    "refunded",
                ]
            )
        ]
        .groupby(
            "account_id",
            as_index=False,
        )["amount_usd"]
        .sum()
        .sort_values(
            [
                "amount_usd",
                "account_id",
            ],
            ascending=[
                False,
                True,
            ],
        )
    )

    top5 = account_revenue.head(5)

    # Join CSAT from latest account snapshot.
    top5_with_csat = top5.merge(
        latest[
            [
                "account_id",
                "account_name",
                "csat_score",
            ]
        ],
        on="account_id",
        how="left",
    )

    top5_csat_flags = [
        {
            "account_id": row["account_id"],
            "account_name": row["account_name"],
            "revenue_usd": row["amount_usd"],
            "csat_score": row["csat_score"],
            "flagged": (
                pd.notna(row["csat_score"])
                and row["csat_score"] <= 2
            ),
        }
        for _, row in top5_with_csat.iterrows()
    ]

    # ---------------------------------------------------------
    # 8. Return deterministic ground truth
    # ---------------------------------------------------------

    return {
        "recognized_revenue_2024": recognized_revenue_2024,
        "refunds": refunds,
        "pending_failed_count": pending_failed_count,
        "pending_failed_exposure": pending_failed_exposure,
        "highest_avg_mrr_region": highest_avg_mrr_region,
        "avg_mrr_by_region": (
            avg_mrr_by_region.to_dict()
        ),
        "enterprise_churn": enterprise_churn,
        "starter_churn": starter_churn,
        "top5_account_order": (
            top5["account_id"].tolist()
        ),
        "top5_csat_flags": top5_csat_flags,
    }


def run_offline():
    """
    Run deterministic evaluation without OpenAI.

    This should work even when OPENAI_API_KEY is missing
    or the OpenAI account has no credits.
    """

    print(
        "CloudNova offline evaluation"
    )
    print(
        "============================"
    )

    print(
        "Mode: deterministic / no LLM"
    )

    print()

    # ---------------------------------------------------------
    # Load and clean data
    # ---------------------------------------------------------

    raw = pd.read_csv(
        DEFAULT_CSV
    )

    cleaned, _, stats = clean_dataframe(
        raw
    )

    print(
        f"Raw rows: {stats['raw_rows']}"
    )

    print(
        f"Clean rows: {stats['clean_rows']}"
    )

    print(
        "Exact duplicates removed: "
        f"{stats['exact_duplicate_rows_removed']}"
    )

    print(
        "Conflicting invoice IDs: "
        f"{stats['conflicting_invoice_ids']}"
    )

    print()

    # ---------------------------------------------------------
    # Calculate ground truth
    # ---------------------------------------------------------

    metrics = calculate_offline_metrics(
        cleaned
    )

    checks = []

    def add_check(
        name,
        actual,
        expected,
        kind="numeric",
        tolerance=0.01,
    ):
        checks.append(
            (
                name,
                actual,
                expected,
                kind,
                tolerance,
            )
        )

    # ---------------------------------------------------------
    # Stakeholder question 1
    # ---------------------------------------------------------

    add_check(
        "revenue_2024",
        metrics[
            "recognized_revenue_2024"
        ],
        32686371.05,
        "numeric",
        0.01,
    )

    # ---------------------------------------------------------
    # Stakeholder question 2
    # ---------------------------------------------------------

    add_check(
        "highest_avg_mrr_region",
        metrics[
            "highest_avg_mrr_region"
        ],
        "APAC",
        "exact",
    )

    # ---------------------------------------------------------
    # Stakeholder question 3
    # ---------------------------------------------------------

    add_check(
        "refunds",
        metrics["refunds"],
        8925163.77,
        "numeric",
        0.01,
    )

    # ---------------------------------------------------------
    # Stakeholder question 4
    # ---------------------------------------------------------

    add_check(
        "enterprise_churn",
        metrics["enterprise_churn"],
        0.2192,
        "numeric",
        0.001,
    )

    add_check(
        "starter_churn",
        metrics["starter_churn"],
        0.1881,
        "numeric",
        0.001,
    )

    # ---------------------------------------------------------
    # Stakeholder question 5
    # ---------------------------------------------------------

    expected_top5 = [
        "ACC-7509",
        "ACC-1420",
        "ACC-9946",
        "ACC-1196",
        "ACC-5211",
    ]

    add_check(
        "top5_account_order",
        metrics[
            "top5_account_order"
        ],
        expected_top5,
        "exact",
    )

    # ---------------------------------------------------------
    # Stakeholder question 6
    # ---------------------------------------------------------

    add_check(
        "pending_failed_count",
        metrics[
            "pending_failed_count"
        ],
        894,
        "numeric",
        0,
    )

    add_check(
        "pending_failed_exposure",
        metrics[
            "pending_failed_exposure"
        ],
        28983255.81,
        "numeric",
        0.01,
    )

    # ---------------------------------------------------------
    # Execute checks
    # ---------------------------------------------------------

    passed = 0

    for (
        name,
        actual,
        expected,
        kind,
        tolerance,
    ) in checks:

        if kind == "exact":
            ok = actual == expected
        else:
            ok = close(
                actual,
                expected,
                tolerance=tolerance,
            )

        symbol = "✓" if ok else "✗"

        print(
            f"{symbol} {name}"
        )

        if not ok:
            print(
                f"    expected: {expected}"
            )
            print(
                f"    actual:   {actual}"
            )

        passed += int(ok)

    # ---------------------------------------------------------
    # Security / production hardening
    # ---------------------------------------------------------

    print()

    try:
        validate_sql(
            "DELETE FROM invoices_clean"
        )

        print(
            "✗ expected_sql_guard"
        )

    except ValueError:
        print(
            "✓ expected_sql_guard "
            "(mutation rejected)"
        )

        passed += 1

    total = len(checks) + 1

    print()
    print(
        f"{passed}/{total} offline checks passed"
    )

    if passed != total:
        raise SystemExit(1)

    print(
        "Offline evaluation passed."
    )


def run_live():
    """
    Run the actual LLM-backed natural-language → SQL path.

    This mode requires OpenAI API credits.
    """

    if not os.getenv(
        "OPENAI_API_KEY"
    ):
        raise SystemExit(
            "OPENAI_API_KEY is required "
            "for --live"
        )

    from app.query_agent import QueryAgent

    if not CASES_FILE.exists():
        raise SystemExit(
            f"Missing evaluation cases: "
            f"{CASES_FILE}"
        )

    with open(
        CASES_FILE,
        encoding="utf-8",
    ) as file:
        cases = json.load(file)

    db = build_database()

    agent = QueryAgent(db)

    print(
        "CloudNova live NL→SQL evaluation"
    )

    print(
        "================================"
    )

    print(
        f"Model: "
        f"{os.getenv('OPENAI_MODEL', 'gpt-4o-mini')}"
    )

    print()

    passed = 0
    failed = 0
    expected_failures = 0

    for case in cases:

        case_id = case["id"]
        question = case["question"]

        print(
            f"[{case_id}] {question}"
        )

        try:
            result = agent.ask(
                question
            )

            if case_id == "expected_failure":
                print(
                    "✗ expected failure did not occur"
                )

                failed += 1

                continue

            print(
                "✓ SQL executed"
            )

            print(
                "SQL:"
            )

            print(
                result.sql
            )

            print(
                "Answer:",
                result.answer,
            )

            if result.assumptions:
                print(
                    "Assumptions:",
                    result.assumptions,
                )

            if result.rows:
                print(
                    "Rows:",
                    result.rows,
                )

            passed += 1

        except Exception as exc:

            if case_id == "expected_failure":

                print(
                    "✓ expected failure:",
                    exc,
                )

                expected_failures += 1

            else:

                print(
                    "✗",
                    exc,
                )

                failed += 1

        print()

    print(
        "================================"
    )

    print(
        f"Passed: {passed}"
    )

    print(
        f"Failed: {failed}"
    )

    print(
        f"Expected failures: "
        f"{expected_failures}"
    )

    if failed:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "CloudNova evaluation harness"
        )
    )

    parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "Run the LLM-backed "
            "natural-language to SQL evaluation. "
            "Requires OPENAI_API_KEY."
        ),
    )

    args = parser.parse_args()

    if args.live:
        run_live()
    else:
        run_offline()


if __name__ == "__main__":
    main()