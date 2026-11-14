from pathlib import Path
import argparse
import hashlib
import json
import platform
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLUMNS = [
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
]
# Explicit accounting/service codes observed in the source; unusual codes are retained.
NON_PRODUCT = {"POST", "DOT", "M", "m", "C2", "D", "S", "BANK CHARGES", "AMAZONFEE", "CRUK", "B"}


def load_raw(path, encoding="cp1252"):
    df = pd.read_csv(
        path,
        encoding=encoding,
        dtype={
            c: "string" for c in ["InvoiceNo", "StockCode", "CustomerID", "Description", "Country"]
        },
    )
    if list(df.columns) != COLUMNS:
        raise ValueError(f"Unexpected source schema: {list(df.columns)}")
    return df


def normalize(raw):
    df = raw.copy()
    for c in ["InvoiceNo", "StockCode", "CustomerID", "Description", "Country"]:
        df[c] = df[c].astype("string").str.strip().replace("", pd.NA)
    for c in ["Quantity", "UnitPrice"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["InvoiceDate"] = pd.to_datetime(df.InvoiceDate, format="%m/%d/%y %H:%M", errors="coerce")
    valid_id = df.CustomerID.str.fullmatch(r"[1-9]\d*(?:\.0+)?", na=False)
    df.loc[~valid_id, "CustomerID"] = pd.NA
    df["CustomerID"] = df.CustomerID.str.replace(r"\.0+$", "", regex=True)
    df["LineAmount"] = df.Quantity * df.UnitPrice
    return df


def profile(df):
    return dict(
        rows=len(df),
        columns=len(df.columns),
        dtypes={c: str(t) for c, t in df.dtypes.items()},
        missing={c: int(v) for c, v in df.isna().sum().items()},
        duplicates=int(df.duplicated().sum()),
        customers=int(df.CustomerID.nunique()),
        invoices=int(df.InvoiceNo.nunique()),
        products=int(df.StockCode.nunique()),
    )


def clean_transactions(raw):
    df = normalize(raw)
    audit, rejected = [], []

    def remove(reason, mask):
        nonlocal df
        mask = mask.fillna(False)
        before = len(df)
        part = df.loc[mask].copy()
        part["SourceRow"] = part.index + 2
        part["ExclusionReason"] = reason
        rejected.append(part)
        df = df.loc[~mask].copy()
        audit.append(dict(step=reason, before=before, removed=len(part), after=len(df)))

    remove("exact_duplicate", df.duplicated(subset=COLUMNS))
    remove(
        "invalid_required_fields",
        df[["InvoiceNo", "StockCode", "InvoiceDate", "Quantity", "UnitPrice"]].isna().any(axis=1)
        | ~np.isfinite(df.Quantity)
        | ~np.isfinite(df.UnitPrice)
        | ~np.isfinite(df.LineAmount),
    )
    remove("cancellation_invoice", df.InvoiceNo.str.upper().str.startswith("C"))
    remove("nonpositive_quantity", df.Quantity <= 0)
    remove("nonpositive_price", df.UnitPrice <= 0)
    remove("non_product_code", df.StockCode.isin(NON_PRODUCT))
    return df.reset_index(drop=True), pd.DataFrame(audit), pd.concat(rejected, ignore_index=True)


def validate_clean(df):
    errors = []
    if df.empty:
        errors.append("empty output")
    if df[["InvoiceNo", "StockCode", "InvoiceDate", "Quantity", "UnitPrice"]].isna().any().any():
        errors.append("missing required fields")
    if not ((df.Quantity > 0) & (df.UnitPrice > 0) & np.isfinite(df.LineAmount)).all():
        errors.append("invalid numeric values")
    if df.InvoiceNo.str.upper().str.startswith("C").any():
        errors.append("cancellation retained")
    if df.StockCode.isin(NON_PRODUCT).any():
        errors.append("service code retained")
    if df.duplicated(subset=COLUMNS).any():
        errors.append("duplicate retained")
    if not np.allclose(df.LineAmount, df.Quantity * df.UnitPrice):
        errors.append("incorrect amount")
    if errors:
        raise ValueError("; ".join(errors))
    return True


def make_eda(raw, clean, figures, metrics):
    figures.mkdir(parents=True, exist_ok=True)
    n = normalize(raw)
    comments = []

    def save(name, title, xlabel, ylabel, comment):
        plt.title(title)
        plt.xlabel(xlabel)
        plt.ylabel(ylabel)
        plt.tight_layout()
        plt.savefig(figures / f"{name}.png", dpi=140)
        plt.close()
        comments.append(f"- `{name}.png`: {comment}")

    for c in ["Quantity", "UnitPrice", "LineAmount"]:
        values = n[c].dropna()
        plt.figure(figsize=(8, 4))
        plt.hist(np.sign(values) * np.log1p(abs(values)), bins=80)
        save(
            c.lower(),
            f"Raw {c}: signed log1p distribution",
            f"sign({c}) * log(1 + abs({c}))",
            "Line count",
            f"Raw min={values.min():,.2f}, median={values.median():,.2f}, max={values.max():,.2f}; signed log scale retains negative values and extremes.",
        )
    n[["Quantity", "UnitPrice", "LineAmount"]].describe(percentiles=[0.01, 0.5, 0.95, 0.99]).to_csv(
        metrics / "raw_numeric_summary.csv"
    )
    monthly = clean.groupby(clean.InvoiceDate.dt.to_period("M")).agg(
        lines=("InvoiceNo", "size"),
        invoices=("InvoiceNo", "nunique"),
        customers=("CustomerID", "nunique"),
        amount=("LineAmount", "sum"),
    )
    monthly.to_csv(metrics / "monthly_sales.csv")
    plt.figure(figsize=(9, 4))
    monthly.invoices.plot(marker="o")
    save(
        "monthly_invoices",
        "Clean purchase invoices per month",
        "Month",
        "Distinct invoices",
        f"Peak observed month: {monthly.invoices.idxmax()} ({monthly.invoices.max():,} invoices). December 2011 is incomplete; counts are not adjusted for exposure.",
    )
    baskets = clean.groupby("InvoiceNo").agg(
        products=("StockCode", "nunique"), units=("Quantity", "sum"), amount=("LineAmount", "sum")
    )
    baskets.describe(percentiles=[0.5, 0.95, 0.99]).to_csv(metrics / "basket_summary.csv")
    for c in ["products", "amount"]:
        plt.figure(figsize=(8, 4))
        plt.hist(np.log1p(baskets[c]), bins=60)
        save(
            "basket_" + c,
            f"Clean invoice {c}",
            f"log(1 + {c})",
            "Invoice count",
            f"Median={baskets[c].median():,.2f}; maximum={baskets[c].max():,.2f}. Large baskets are retained.",
        )
    top = (
        clean.groupby("StockCode")
        .agg(units=("Quantity", "sum"), invoices=("InvoiceNo", "nunique"))
        .sort_values("units", ascending=False)
        .head(15)
    )
    top.to_csv(metrics / "top_products.csv")
    plt.figure(figsize=(9, 5))
    top.units.sort_values().plot.barh()
    save(
        "top_products",
        "Top products by purchased units",
        "Units",
        "StockCode",
        f"Highest purchased quantity: {top.index[0]} ({top.units.iloc[0]:,} units). This ranks units, not association support.",
    )
    countries = clean.groupby("Country").CustomerID.nunique().sort_values(ascending=False)
    countries.to_csv(metrics / "customers_by_country.csv")
    plt.figure(figsize=(9, 5))
    countries.head(12).sort_values().plot.barh()
    save(
        "customer_countries",
        "Known customers by country (top 12)",
        "Distinct known customers",
        "Country",
        f"Largest observed group: {countries.index[0]} ({countries.iloc[0]:,}). Missing IDs are excluded; customers may appear in multiple countries.",
    )
    anomaly = pd.Series(
        {
            "C invoices": int(n.InvoiceNo.str.upper().str.startswith("C").sum()),
            "Quantity <= 0": int((n.Quantity <= 0).sum()),
            "UnitPrice <= 0": int((n.UnitPrice <= 0).sum()),
            "Missing CustomerID": int(n.CustomerID.isna().sum()),
        }
    )
    plt.figure(figsize=(9, 4))
    anomaly.plot.bar(rot=15)
    save(
        "anomalies",
        "Raw quality flags (overlapping)",
        "Flag",
        "Line count",
        "Flags overlap and must not be summed as unique excluded rows. Negative quantities without C prefix can represent adjustments or returns; causes are unverified.",
    )
    anomaly.to_csv(metrics / "raw_anomalies.csv")
    n.StockCode.value_counts().loc[lambda s: s.index.isin(NON_PRODUCT)].to_csv(
        metrics / "non_product_codes.csv"
    )
    return comments


def run(
    input_path=Path("data/raw/Online_Retail.csv"),
    output_dir=Path("data/processed"),
    encoding="cp1252",
):
    input_path, output_dir = Path(input_path), Path(output_dir)
    if output_dir.resolve() == input_path.parent.resolve():
        raise ValueError("Output cannot be raw directory")
    raw = load_raw(input_path, encoding)
    clean, audit, excluded = clean_transactions(raw)
    validate_clean(clean)
    output_dir.mkdir(parents=True, exist_ok=True)
    # CSV is the documented fallback: no extra Parquet dependency is needed.
    output = output_dir / "cleaned_transactions.csv"
    clean.to_csv(output, index=False, date_format="%Y-%m-%d %H:%M:%S")
    excluded.to_csv(output_dir / "excluded_transactions.csv", index=False)
    metrics = Path("results/metrics")
    metrics.mkdir(parents=True, exist_ok=True)
    audit.to_csv(metrics / "cleaning_audit.csv", index=False)
    n = normalize(raw)
    summary = {
        "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
        "encoding": encoding,
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "matplotlib": matplotlib.__version__,
        "raw": profile(raw),
        "clean": profile(clean),
        "date_min": str(n.InvoiceDate.min()),
        "date_max": str(n.InvoiceDate.max()),
        "invalid_customer_ids": int((raw.CustomerID.notna() & n.CustomerID.isna()).sum()),
        "clean_missing_description": int(clean.Description.isna().sum()),
        "invoice_multiple_known_customers": int(
            (clean.groupby("InvoiceNo").CustomerID.nunique() > 1).sum()
        ),
        "invoice_multiple_dates": int((clean.groupby("InvoiceNo").InvoiceDate.nunique() > 1).sum()),
        "stockcodes_multiple_descriptions": int(
            (clean.groupby("StockCode").Description.nunique() > 1).sum()
        ),
        "output": output.as_posix(),
    }
    (metrics / "data_profile.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    comments = make_eda(raw, clean, Path("results/figures"), metrics)
    report = (
        "# Data Processing: actual run\n\n"
        + "```json\n"
        + json.dumps(summary, indent=2)
        + "\n```\n\n## Sequential exclusion audit\n\n"
        + audit.to_string(index=False)
        + "\n\n## Figure observations\n\n"
        + "\n".join(comments)
    )
    Path("reports").mkdir(exist_ok=True)
    Path("reports/data_processing_results.md").write_text(report, encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(audit.to_string(index=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reproducible purchase-only data processing")
    parser.add_argument("--input", type=Path, default=Path("data/raw/Online_Retail.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--encoding", default="cp1252")
    args = parser.parse_args()
    run(args.input, args.output_dir, args.encoding)
