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
    Return the latest invoice snapshot for each account.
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
    Calculate deterministic ground truth directly from
    the cleaned dataset.

    No LLM is used here.
    """

    # ---------------------------------------------------------
    # Revenue in 2024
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
    # Refunds
    # ---------------------------------------------------------

    refunded = cleaned[
        cleaned["status"] == "refunded"
    ]

    refunds = -refunded[
        "amount_usd"
    ].sum()

    # ---------------------------------------------------------
    # Pending / failed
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
    # Latest account snapshot
    # ---------------------------------------------------------

    latest = latest_account_snapshot(
        cleaned
    )

    # ---------------------------------------------------------
    # Average MRR by region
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
    # Churn by plan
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
    # Top five accounts by net revenue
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

    flagged_low_csat = [
        row["account_id"]
        for _, row in top5_with_csat.iterrows()
        if (
            pd.notna(row["csat_score"])
            and row["csat_score"] <= 2
        )
    ]

    return {
        "revenue_usd": recognized_revenue_2024,
        "refunds_usd": refunds,
        "count": pending_failed_count,
        "exposure_usd": pending_failed_exposure,
        "region": highest_avg_mrr_region,
        "avg_mrr_usd": (
            avg_mrr_by_region.iloc[0]
            if not avg_mrr_by_region.empty
            else None
        ),
        "enterprise": enterprise_churn,
        "starter": starter_churn,
        "account_ids": (
            top5["account_id"].tolist()
        ),
        "flagged_low_csat": flagged_low_csat,
    }


def compare_expected(
    case_id: str,
    actual: dict,
    expected: dict,
) -> tuple[bool, list[str]]:
    """
    Compare an agent result against the expected result
    declared in cases.json.
    """

    errors: list[str] = []

    if case_id == "revenue_2024":

        if not close(
            actual.get("revenue_usd"),
            expected["revenue_usd"],
        ):
            errors.append(
                "revenue_usd mismatch"
            )

    elif case_id == "avg_mrr_region":

        if (
            actual.get("region")
            != expected["region"]
        ):
            errors.append(
                "region mismatch"
            )

        if not close(
            actual.get("avg_mrr_usd"),
            expected["avg_mrr_usd"],
            tolerance=0.1,
        ):
            errors.append(
                "avg_mrr_usd mismatch"
            )

    elif case_id == "refunds":

        if not close(
            actual.get("refunds_usd"),
            expected["refunds_usd"],
        ):
            errors.append(
                "refunds_usd mismatch"
            )

    elif case_id == "churn":

        if not close(
            actual.get("enterprise"),
            expected["enterprise"],
            tolerance=0.001,
        ):
            errors.append(
                "enterprise churn mismatch"
            )

        if not close(
            actual.get("starter"),
            expected["starter"],
            tolerance=0.001,
        ):
            errors.append(
                "starter churn mismatch"
            )

    elif case_id == "top5":

        if (
            actual.get("account_ids")
            != expected["account_ids"]
        ):
            errors.append(
                "top 5 account ordering mismatch"
            )

        if (
            actual.get("flagged_low_csat")
            != expected["flagged_low_csat"]
        ):
            errors.append(
                "CSAT flags mismatch"
            )

    elif case_id == "pending_failed":

        if (
            actual.get("count")
            != expected["count"]
        ):
            errors.append(
                "pending/failed count mismatch"
            )

        if not close(
            actual.get("exposure_usd"),
            expected["exposure_usd"],
        ):
            errors.append(
                "pending/failed exposure mismatch"
            )

    return (
        len(errors) == 0,
        errors,
    )


def run_offline():
    """
    Deterministic ground-truth evaluation.

    This mode does not call OpenAI and does not require
    OPENAI_API_KEY.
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

    metrics = calculate_offline_metrics(
        cleaned
    )

    # ---------------------------------------------------------
    # Compare deterministic calculations against the
    # expected stakeholder answers.
    # ---------------------------------------------------------

    with open(
        CASES_FILE,
        encoding="utf-8",
    ) as file:
        cases = json.load(file)

    passed = 0
    failed = 0

    for case in cases:

        case_id = case["id"]

        if case_id == "expected_failure":
            continue

        ok, errors = compare_expected(
            case_id,
            metrics,
            case["expected"],
        )

        if ok:
            print(
                f"✓ {case_id}"
            )
            passed += 1

        else:
            print(
                f"✗ {case_id}"
            )

            for error in errors:
                print(
                    f"    {error}"
                )

            failed += 1

    # ---------------------------------------------------------
    # SQL security test
    # ---------------------------------------------------------

    try:
        validate_sql(
            "DELETE FROM invoices_clean"
        )

        print(
            "✗ expected_sql_guard"
        )

        failed += 1

    except ValueError:

        print(
            "✓ expected_sql_guard "
            "(mutation rejected)"
        )

        passed += 1

    # ---------------------------------------------------------
    # Expected unsupported question
    # ---------------------------------------------------------

    expected_failure = next(
        (
            case
            for case in cases
            if case["id"]
            == "expected_failure"
        ),
        None,
    )

    if expected_failure:
        expected_unsupported = (
            expected_failure
            .get("expected", {})
            .get("unsupported")
            is True
        )

        if expected_unsupported:
            print(
                "✓ expected_failure "
                "(unsupported question documented)"
            )
            passed += 1
        else:
            print(
                "✗ expected_failure"
            )
            failed += 1

    total = passed + failed

    print()
    print(
        f"{passed}/{total} offline checks passed"
    )

    if failed:
        raise SystemExit(1)

    print(
        "Offline evaluation passed."
    )


def extract_scalar(
    rows: list[dict],
):
    """
    Extract a single value from a one-row/one-column query.
    """

    if (
        len(rows) == 1
        and len(rows[0]) == 1
    ):
        return next(
            iter(rows[0].values())
        )

    return None


def run_live():
    """
    Run the LLM-backed NL → SQL evaluation.

    Requires an OpenAI API key and available API credits.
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

        print(
            f"[{case_id}] "
            f"{case['question']}"
        )

        # -----------------------------------------------------
        # Expected unsupported question
        # -----------------------------------------------------

        if case_id == "expected_failure":

            try:
                agent.ask(
                    case["question"]
                )

                print(
                    "✗ expected failure did not occur"
                )

                failed += 1

            except Exception as exc:

                print(
                    "✓ expected failure:"
                )

                print(
                    f"    {exc}"
                )

                expected_failures += 1

            print()
            continue

        # -----------------------------------------------------
        # Normal question
        # -----------------------------------------------------

        try:
            result = agent.ask(
                case["question"]
            )

            print(
                "Generated SQL:"
            )

            print(
                result.sql
            )

            print()

            print(
                "Answer:",
                result.answer,
            )

            # -------------------------------------------------
            # For simple aggregate queries, compare the
            # actual DuckDB result against expected values.
            # -------------------------------------------------

            rows = result.rows

            if case_id == "revenue_2024":

                value = extract_scalar(
                    rows
                )

                ok = close(
                    value,
                    case["expected"][
                        "revenue_usd"
                    ],
                )

            elif case_id == "refunds":

                value = extract_scalar(
                    rows
                )

                ok = close(
                    value,
                    case["expected"][
                        "refunds_usd"
                    ],
                )

            elif case_id == "avg_mrr_region":

                # Expect the query to return the region
                # and average MRR.
                if not rows:
                    ok = False

                else:
                    first = rows[0]

                    region = (
                        first.get("region")
                    )

                    avg_mrr = (
                        first.get(
                            "avg_mrr_usd"
                        )
                    )

                    ok = (
                        region
                        == case["expected"][
                            "region"
                        ]
                        and close(
                            avg_mrr,
                            case["expected"][
                                "avg_mrr_usd"
                            ],
                            tolerance=0.1,
                        )
                    )

            elif case_id == "churn":

                # Expect two rows:
                # enterprise + starter.
                values = {
                    str(row.get("plan")): row.get(
                        "churn_rate"
                    )
                    for row in rows
                }

                ok = (
                    close(
                        values.get(
                            "enterprise"
                        ),
                        case["expected"][
                            "enterprise"
                        ],
                        tolerance=0.001,
                    )
                    and close(
                        values.get(
                            "starter"
                        ),
                        case["expected"][
                            "starter"
                        ],
                        tolerance=0.001,
                    )
                )

            elif case_id == "top5":

                returned_ids = [
                    row.get(
                        "account_id"
                    )
                    for row in rows[:5]
                ]

                ok = (
                    returned_ids
                    == case["expected"][
                        "account_ids"
                    ]
                )

            elif case_id == "pending_failed":

                if not rows:
                    ok = False

                else:
                    first = rows[0]

                    count = first.get(
                        "count"
                    )

                    exposure = first.get(
                        "exposure_usd"
                    )

                    ok = (
                        count
                        == case["expected"][
                            "count"
                        ]
                        and close(
                            exposure,
                            case["expected"][
                                "exposure_usd"
                            ],
                        )
                    )

            else:
                ok = False

            if ok:
                print(
                    "✓ PASS — result matches "
                    "expected answer"
                )
                passed += 1

            else:
                print(
                    "✗ FAIL — result does not "
                    "match expected answer"
                )
                failed += 1

        except Exception as exc:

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
            "natural-language → SQL evaluation. "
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