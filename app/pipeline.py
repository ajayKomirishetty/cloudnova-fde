from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_CSV = ROOT / "data" / "cloudnova_invoices.csv"
DB_PATH = ROOT / "cloudnova.duckdb"
AUDIT_PATH = ROOT / "data_quality_conflicts.csv"


PLAN_MAP = {
    "starter": "starter",
    "start": "starter",
    "tier 1": "starter",
    "pro": "pro",
    "professional": "pro",
    "tier 2": "pro",
    "enterprise": "enterprise",
    "ent": "enterprise",
    "tier 3": "enterprise",
}

STATUS_MAP = {
    "paid": "paid",
    "complete": "paid",
    "completed": "paid",
    "success": "paid",
    "pending": "pending",
    "in_review": "pending",
    "awaiting": "pending",
    "failed": "failed",
    "declined": "failed",
    "error": "failed",
    "refunded": "refunded",
    "refund": "refunded",
    "charged_back": "refunded",
    "void": "void",
    "cancelled": "void",
    "canceled": "void",
}

CYCLE_MAP = {
    "monthly": "monthly",
    "annual": "annual",
    "annually": "annual",
    "yearly": "annual",
}

BOOL_MAP = {
    "1": True,
    "true": True,
    "yes": True,
    "y": True,
    "0": False,
    "false": False,
    "no": False,
    "n": False,
}

PAYMENT_MAP = {
    "ach": "ach",
    "credit card": "credit_card",
    "credit_card": "credit_card",
    "wire": "wire",
    "wire transfer": "wire",
    "invoice": "invoice",
}

FX = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
}

LIST_PRICE = {
    "starter": 49.0,
    "pro": 99.0,
    "enterprise": 299.0,
}

STATUS_RANK = {
    "refunded": 5,
    "paid": 4,
    "pending": 3,
    "failed": 2,
    "void": 1,
}


def parse_amount(value: Any) -> float:
    if pd.isna(value):
        raise ValueError("amount cannot be null")

    text = str(value).strip()

    text = text.replace(",", "")
    text = re.sub(r"[$€£]", "", text)
    text = re.sub(
        r"\b(?:USD|EUR|GBP)\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"[^0-9.\-]", "", text)

    if not text or text in {"-", "."}:
        raise ValueError(f"unparseable amount: {value!r}")

    return float(text)


def parse_date(value: Any) -> pd.Timestamp:
    if pd.isna(value):
        return pd.NaT

    text = str(value).strip()

    formats = (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%m/%d/%Y",
        "%b %d %Y",
        "%d-%m-%Y",
    )

    for fmt in formats:
        try:
            return pd.to_datetime(text, format=fmt)
        except ValueError:
            continue

    raise ValueError(f"unparseable date: {value!r}")


def clean_email(value: Any) -> str | None:
    if pd.isna(value):
        return None

    text = str(value).strip()

    if not text:
        return None

    text = text.replace("_at_", "@")

    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
        return text.lower()

    return None


def normalize_bool(value: Any) -> bool:
    key = str(value).strip().lower()

    if key not in BOOL_MAP:
        raise ValueError(f"unknown boolean: {value!r}")

    return BOOL_MAP[key]


def _normalize_map(
    series: pd.Series,
    mapping: dict[str, str],
    name: str,
) -> pd.Series:

    normalized = (
        series
        .astype(str)
        .str.strip()
        .str.lower()
        .map(mapping)
    )

    invalid = normalized.isna()

    if invalid.any():
        values = sorted(
            series[invalid]
            .astype(str)
            .unique()
            .tolist()
        )

        raise ValueError(
            f"unknown {name} values: {values}"
        )

    return normalized


def clean_dataframe(
    raw: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:

    required = {
        "invoice_id",
        "account_id",
        "account_name",
        "contact_email",
        "region",
        "industry",
        "plan",
        "billing_cycle",
        "seats",
        "currency",
        "amount",
        "discount_pct",
        "status",
        "payment_method",
        "signup_date",
        "invoice_date",
        "churned",
        "csat_score",
        "support_tickets",
    }

    missing = required - set(raw.columns)

    if missing:
        raise ValueError(
            f"missing columns: {sorted(missing)}"
        )

    df = raw.copy()

    # --------------------------------------------------
    # Exact duplicates
    # --------------------------------------------------

    exact_duplicates = int(df.duplicated().sum())

    df = df.drop_duplicates().copy()

    # --------------------------------------------------
    # Normalize categorical fields
    # --------------------------------------------------

    df["plan"] = _normalize_map(
        df["plan"],
        PLAN_MAP,
        "plan",
    )

    df["status"] = _normalize_map(
        df["status"],
        STATUS_MAP,
        "status",
    )

    df["billing_cycle"] = _normalize_map(
        df["billing_cycle"],
        CYCLE_MAP,
        "billing_cycle",
    )

    df["payment_method"] = df["payment_method"].map(
        lambda value: (
            None
            if pd.isna(value)
            else PAYMENT_MAP.get(
                str(value).strip().lower()
            )
        )
    )

    # --------------------------------------------------
    # Contact information
    # --------------------------------------------------

    df["contact_email"] = df["contact_email"].map(
        clean_email
    )

    # --------------------------------------------------
    # Booleans
    # --------------------------------------------------

    df["churned"] = df["churned"].map(
        normalize_bool
    )

    # --------------------------------------------------
    # Dates
    # --------------------------------------------------

    df["signup_date"] = (
        df["signup_date"]
        .map(parse_date)
        .dt.date
    )

    df["invoice_date"] = (
        df["invoice_date"]
        .map(parse_date)
        .dt.date
    )

    # --------------------------------------------------
    # Numeric fields
    # --------------------------------------------------

    df["amount"] = df["amount"].map(
        parse_amount
    )

    df["currency"] = (
        df["currency"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    if not df["currency"].isin(FX).all():
        raise ValueError(
            "unsupported currency found"
        )

    df["seats"] = (
        pd.to_numeric(
            df["seats"],
            errors="raise",
        )
        .astype(int)
    )

    df["discount_pct"] = (
        pd.to_numeric(
            df["discount_pct"],
            errors="raise",
        )
        .astype(float)
    )

    df["csat_score"] = pd.to_numeric(
        df["csat_score"],
        errors="coerce",
    )

    df["support_tickets"] = (
        pd.to_numeric(
            df["support_tickets"],
            errors="raise",
        )
        .astype(int)
    )

    # --------------------------------------------------
    # Validation
    # --------------------------------------------------

    if (df["seats"] <= 0).any():
        raise ValueError(
            "seats must be > 0"
        )

    if (~df["discount_pct"].between(0, 100)).any():
        raise ValueError(
            "discount_pct must be between 0 and 100"
        )

    invalid_csat = (
        ~df["csat_score"].isna()
        & ~df["csat_score"].between(1, 5)
    )

    if invalid_csat.any():
        raise ValueError(
            "csat_score must be 1-5 or null"
        )

    if (df["support_tickets"] < 0).any():
        raise ValueError(
            "support_tickets must be >= 0"
        )

    # --------------------------------------------------
    # Derived business metrics
    # --------------------------------------------------

    df["amount_usd"] = (
        df["amount"]
        * df["currency"].map(FX)
    )

    df["mrr_usd"] = (
        df["plan"].map(LIST_PRICE)
        * df["seats"]
        * (
            1
            - df["discount_pct"] / 100
        )
    )

    # --------------------------------------------------
    # Detect conflicts before invoice-ID dedup
    # --------------------------------------------------

    conflict_rows = []

    for invoice_id, group in df.groupby(
        "invoice_id",
        sort=False,
    ):

        if len(group) <= 1:
            continue

        statuses = sorted(
            group["status"]
            .unique()
            .tolist()
        )

        if len(statuses) > 1:
            conflict_rows.append(
                {
                    "invoice_id": invoice_id,
                    "statuses_seen": ",".join(statuses),
                    "resolution": (
                        "highest status precedence: "
                        "refunded > paid > pending > failed > void"
                    ),
                }
            )

    audit = pd.DataFrame(
        conflict_rows
    )

    conflict_ids = (
        set(audit["invoice_id"])
        if not audit.empty
        else set()
    )

    # --------------------------------------------------
    # Deterministic conflict resolution
    # --------------------------------------------------

    df["_status_rank"] = (
        df["status"].map(STATUS_RANK)
    )

    df["dedup_conflict"] = (
        df["invoice_id"].isin(conflict_ids)
    )

    df = (
        df.sort_values(
            [
                "invoice_id",
                "_status_rank",
            ],
            ascending=[
                True,
                False,
            ],
        )
        .drop_duplicates(
            "invoice_id",
            keep="first",
        )
        .drop(columns="_status_rank")
        .reset_index(drop=True)
    )

    # --------------------------------------------------
    # Write audit artifact
    # --------------------------------------------------

    if not audit.empty:
        audit.to_csv(
            AUDIT_PATH,
            index=False,
        )
    else:
        pd.DataFrame(
            columns=[
                "invoice_id",
                "statuses_seen",
                "resolution",
            ]
        ).to_csv(
            AUDIT_PATH,
            index=False,
        )

    stats = {
        "raw_rows": len(raw),
        "exact_duplicate_rows_removed": exact_duplicates,
        "clean_rows": len(df),
        "unique_accounts": int(
            df["account_id"].nunique()
        ),
        "conflicting_invoice_ids": len(
            conflict_ids
        ),
    }

    return df, audit, stats


def build_database(
    csv_path: str | Path = DEFAULT_CSV,
    db_path: str | Path = DB_PATH,
):

    raw = pd.read_csv(csv_path)

    cleaned, _, _ = clean_dataframe(raw)

    import duckdb

    con = duckdb.connect(
        str(db_path)
    )

    con.register(
        "cleaned_df",
        cleaned,
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE invoices_clean
        AS SELECT * FROM cleaned_df
        """
    )

    return con


def data_quality_report(con) -> str:

    stats = con.execute(
        """
        SELECT
            COUNT(*) AS rows,
            COUNT(DISTINCT account_id) AS accounts,
            SUM(
                CASE
                    WHEN dedup_conflict
                    THEN 1
                    ELSE 0
                END
            ) AS conflict_rows,
            SUM(
                CASE
                    WHEN status = 'paid'
                    THEN amount_usd
                    ELSE 0
                END
            ) AS paid_usd
        FROM invoices_clean
        """
    ).fetchone()

    return (
        "Data quality / model report\n"
        "---------------------------\n"
        f"- cleaned invoices: {stats[0]:,}\n"
        f"- accounts: {stats[1]:,}\n"
        f"- conflict invoices: {stats[2]:,}\n"
        f"- paid invoice USD total: "
        f"${stats[3]:,.2f}\n"
        f"- conflict audit: {AUDIT_PATH.name}"
    )