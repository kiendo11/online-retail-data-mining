"""Build customer RFM from cleaned purchases; run from the repository root."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


REQUIRED = ["CustomerID", "InvoiceNo", "InvoiceDate", "LineAmount"]


def load_transactions(path):
    """Read only the columns needed for RFM, preserving identifier strings."""
    return pd.read_csv(
        path,
        usecols=REQUIRED,
        dtype={"CustomerID": "string", "InvoiceNo": "string"},
        parse_dates=["InvoiceDate"],
    )


def build_rfm(transactions, reference_date=None):
    """Return unscaled RFM and an audit. Recency uses calendar days.

    The default reference is one day after the latest date in the entire
    cleaned input, including purchases without a customer ID. No rows are
    removed except those without an ID; other invalid inputs raise errors.
    """
    missing = set(REQUIRED) - set(transactions.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    df = transactions[REQUIRED].copy()
    if df.empty:
        raise ValueError("No transactions to aggregate")
    for column in ["CustomerID", "InvoiceNo"]:
        df[column] = df[column].astype("string").str.strip().replace("", pd.NA)
    df["InvoiceDate"] = pd.to_datetime(df.InvoiceDate, errors="raise")
    df["LineAmount"] = pd.to_numeric(df.LineAmount, errors="raise")
    if df[["InvoiceNo", "InvoiceDate", "LineAmount"]].isna().any().any():
        raise ValueError("Missing invoice, date or amount in cleaned input")
    if not (np.isfinite(df.LineAmount) & (df.LineAmount > 0)).all():
        raise ValueError("Purchase amounts must be finite and positive")
    if df.InvoiceNo.str.upper().str.startswith("C").any():
        raise ValueError("Cancellation invoices are not valid purchases")
    latest_date = df.InvoiceDate.max().normalize()
    reference = (
        latest_date + pd.Timedelta(days=1)
        if reference_date is None
        else pd.Timestamp(reference_date).normalize()
    )
    if pd.isna(reference) or reference < latest_date:
        raise ValueError("Reference date must be valid and not precede the latest purchase")
    known = df.loc[df.CustomerID.notna()].copy()
    if known.empty:
        raise ValueError("No purchases with a known CustomerID")
    if (known.groupby("InvoiceNo").CustomerID.nunique() > 1).any():
        raise ValueError("An invoice is assigned to multiple known customers")

    grouped = known.groupby("CustomerID", sort=True)
    rfm = grouped.agg(
        LastPurchase=("InvoiceDate", "max"),
        Frequency=("InvoiceNo", "nunique"),
        Monetary=("LineAmount", "sum"),
    )
    rfm["Recency"] = (reference - rfm.LastPurchase.dt.normalize()).dt.days
    rfm = rfm.reset_index()[["CustomerID", "Recency", "Frequency", "Monetary"]]
    validate_rfm(rfm)
    if len(rfm) != known.CustomerID.nunique():
        raise ValueError("Customer count mismatch")
    if not np.isclose(rfm.Monetary.sum(), known.LineAmount.sum(), rtol=1e-10, atol=1e-6):
        raise ValueError("Monetary total does not match input purchases")
    summary = {
        "input_rows": len(df),
        "excluded_missing_customer_id_rows": int(df.CustomerID.isna().sum()),
        "used_rows": len(known),
        "customers": len(rfm),
        "known_customer_invoices": int(known.InvoiceNo.nunique()),
        "reference_date": reference.strftime("%Y-%m-%d"),
        "reference_policy": "latest cleaned calendar date + 1 day"
        if reference_date is None
        else "explicit calendar date",
        "recency_unit": "calendar days",
        "monetary_definition": "sum of cleaned purchase LineAmount; not net of returns",
        "monetary_total": float(rfm.Monetary.sum()),
        "validation": "passed",
    }
    return rfm, summary


def validate_rfm(rfm):
    """Reject invalid customer keys, ranges and non-integer R/F values."""
    if list(rfm.columns) != ["CustomerID", "Recency", "Frequency", "Monetary"]:
        raise ValueError("Unexpected RFM schema")
    if rfm.empty or rfm.isna().any().any() or rfm.CustomerID.duplicated().any():
        raise ValueError("Empty RFM, missing values or duplicate customer keys")
    if rfm.CustomerID.astype("string").str.strip().eq("").any():
        raise ValueError("Empty customer key")
    for column, minimum in [("Recency", 0), ("Frequency", 1)]:
        values = rfm[column]
        if not (np.isfinite(values) & (values >= minimum) & (values == np.floor(values))).all():
            raise ValueError(f"Invalid {column}")
    if not (np.isfinite(rfm.Monetary) & (rfm.Monetary > 0)).all():
        raise ValueError("Invalid Monetary")


def run(
    input_path=Path("data/processed/cleaned_transactions.csv"),
    output_path=Path("data/processed/customer_rfm.csv"),
    summary_path=Path(".local-notes/rfm_summary.json"),
    reference_date=None,
):
    input_path, output_path, summary_path = map(Path, [input_path, output_path, summary_path])
    paths = [p.resolve() for p in [input_path, output_path, summary_path]]
    if len(set(paths)) != 3:
        raise ValueError("Input, output and summary paths must be different")
    raw_dir = Path("data/raw").resolve()
    if any(p.is_relative_to(raw_dir) for p in paths[1:]):
        raise ValueError("Cannot write RFM outputs into data/raw")
    rfm, summary = build_rfm(load_transactions(input_path), reference_date)
    summary.update(
        input=input_path.as_posix(),
        output=output_path.as_posix(),
        input_sha256=hashlib.sha256(input_path.read_bytes()).hexdigest(),
        pandas=pd.__version__,
        numpy=np.__version__,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rfm.to_csv(output_path, index=False)
    exported = pd.read_csv(output_path, dtype={"CustomerID": "string"})
    validate_rfm(exported)
    pd.testing.assert_frame_equal(rfm, exported, check_dtype=False, rtol=1e-10, atol=1e-6)
    summary["export_roundtrip"] = "passed"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return rfm, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path("data/processed/cleaned_transactions.csv")
    )
    parser.add_argument("--output", type=Path, default=Path("data/processed/customer_rfm.csv"))
    parser.add_argument("--summary", type=Path, default=Path(".local-notes/rfm_summary.json"))
    parser.add_argument("--reference-date", help="Optional reference date, YYYY-MM-DD")
    args = parser.parse_args()
    run(args.input, args.output, args.summary, args.reference_date)
