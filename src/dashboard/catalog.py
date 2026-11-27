"""Build product display names from cleaned data: python -m src.dashboard.catalog."""

import pandas as pd

from .data import ROOT, METRICS


def build():
    source = ROOT / "data/processed/cleaned_transactions.csv"
    frame = pd.read_csv(source, usecols=["StockCode", "Description"], dtype="string")
    frame["Description"] = frame.Description.str.strip()
    frame = frame.dropna().loc[lambda df: df.Description.ne("")]
    # Most frequent description per code; alphabetical tie-break for repeatability.
    names = (
        frame.value_counts()
        .rename("rows")
        .reset_index()
        .sort_values(["StockCode", "rows", "Description"], ascending=[True, False, True])
        .drop_duplicates("StockCode")[["StockCode", "Description"]]
    )
    target = ROOT / METRICS / "product_names.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    names.to_csv(target, index=False)
    print(f"Saved {len(names)} product names to {target.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
