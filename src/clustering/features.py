"""Compare raw and log1p RFM, each standardized independently."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.preprocessing import StandardScaler

from src.clustering.rfm import validate_rfm


FEATURES = ["Recency", "Frequency", "Monetary"]


def prepare_features(rfm):
    """Keep all customers; return two frames and parameters in feature order."""
    validate_rfm(rfm)
    original = rfm[FEATURES].astype(float)
    tables, parameters = {}, {}
    for name, values in [("standardized", original), ("log1p_standardized", np.log1p(original))]:
        scaler = StandardScaler()
        transformed = scaler.fit_transform(values)
        constant = scaler.var_ == 0
        if not np.isfinite(transformed).all():
            raise ValueError("Non-finite standardized features")
        np.testing.assert_allclose(transformed.mean(axis=0), 0, atol=1e-12)
        np.testing.assert_allclose(
            transformed.std(axis=0, ddof=0), (~constant).astype(float), atol=1e-12
        )
        restored = scaler.inverse_transform(transformed)
        if name.startswith("log1p"):
            restored = np.expm1(restored)
        np.testing.assert_allclose(restored, original, rtol=1e-10, atol=1e-8)
        table = pd.DataFrame(transformed, columns=FEATURES, index=rfm.index)
        table.insert(0, "CustomerID", rfm.CustomerID)
        tables[name] = table
        parameters[name] = {
            "steps": ["log1p", "StandardScaler"]
            if name.startswith("log1p")
            else ["StandardScaler"],
            "mean": scaler.mean_.tolist(),
            "scale": scaler.scale_.tolist(),
            "variance_ddof0": scaler.var_.tolist(),
            "constant_features": [f for f, flag in zip(FEATURES, constant) if flag],
        }
    return tables, parameters


def describe(values):
    stats = values.describe(percentiles=[0.25, 0.5, 0.75, 0.95, 0.99]).T
    stats["skew"] = values.skew()
    return stats


def make_figures(rfm, tables, figures):
    """Save report images and vector copies without embedding customer data."""
    figures.mkdir(parents=True, exist_ok=True)
    paths = []

    def save(fig, name):
        fig.tight_layout()
        for extension in ["png", "svg"]:
            path = figures / f"clustering_{name}.{extension}"
            fig.savefig(path, dpi=300)
            paths.append(path.as_posix())
        plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    for ax, feature in zip(axes, FEATURES):
        ax.hist(rfm[feature], bins=50, edgecolor="white")
        ax.set(
            title=feature,
            xlabel={
                "Recency": "Days",
                "Frequency": "Distinct invoices",
                "Monetary": "Purchase value (source currency)",
            }[feature],
            ylabel="Customers",
        )
    fig.suptitle(f"Original RFM distributions (n={len(rfm):,}; all customers retained)")
    save(fig, "rfm_original")

    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    for i, feature in enumerate(FEATURES):
        for row, values, label in [
            (0, rfm[feature], f"{feature} (original)"),
            (1, np.log1p(rfm[feature]), f"ln(1 + {feature})"),
        ]:
            axes[row, i].hist(values, bins=50, edgecolor="white")
            axes[row, i].set(xlabel=label, ylabel="Customers", title=label)
    fig.suptitle(f"Original vs log1p RFM (n={len(rfm):,}; different x-axis scales)")
    save(fig, "rfm_log1p_comparison")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, (name, table) in zip(axes, tables.items()):
        ax.boxplot([table[f] for f in FEATURES], tick_labels=FEATURES, showfliers=True)
        ax.set(
            title=name.replace("_", " "),
            ylabel="Standardized value (population SD units)",
            xlabel="Feature",
        )
        ax.axhline(0, color="grey", linewidth=0.7)
    fig.suptitle(f"Standardized RFM: all outliers retained (n={len(rfm):,})")
    save(fig, "rfm_standardized_boxplots")
    return paths


def run(input_path=Path("data/processed/customer_rfm.csv")):
    input_path = Path(input_path)
    reserved = [
        Path("data/processed") / f"rfm_{name}.csv"
        for name in ["standardized", "log1p_standardized"]
    ]
    reserved += [
        Path("results/metrics") / name
        for name in [
            "clustering_rfm_original_summary.csv",
            "clustering_rfm_log1p_summary.csv",
            "clustering_feature_config.json",
        ]
    ]
    if input_path.resolve() in [p.resolve() for p in reserved]:
        raise ValueError("Input cannot be an output path")
    source_hash = hashlib.sha256(input_path.read_bytes()).hexdigest()
    rfm = pd.read_csv(input_path, dtype={"CustomerID": "string"})
    tables, parameters = prepare_features(rfm)
    metrics = Path("results/metrics")
    metrics.mkdir(parents=True, exist_ok=True)
    original = rfm[FEATURES].astype(float)
    for name, values in [("original", original), ("log1p", np.log1p(original))]:
        describe(values).to_csv(
            metrics / f"clustering_rfm_{name}_summary.csv", index_label="feature"
        )
    outputs = {}
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        path = Path("data/processed") / f"rfm_{name}.csv"
        if path.resolve() == input_path.resolve():
            raise ValueError("Output cannot overwrite the input")
        table.to_csv(path, index=False)
        exported = pd.read_csv(path, dtype={"CustomerID": "string"})
        pd.testing.assert_frame_equal(table, exported, check_exact=False, atol=1e-12, rtol=1e-10)
        outputs[name] = path.as_posix()
    images = make_figures(rfm, tables, Path("results/figures"))
    assert source_hash == hashlib.sha256(input_path.read_bytes()).hexdigest(), "Input changed"
    config = {
        "input": input_path.as_posix(),
        "input_sha256": source_hash,
        "customers": len(rfm),
        "features": FEATURES,
        "identifier_excluded_from_features": "CustomerID",
        "outlier_policy": "retain all customers; no clipping",
        "fit_scope": "entire customer RFM; descriptive unsupervised segmentation, not a train/test evaluation",
        "standard_scaler_std_ddof": 0,
        "versions": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scikit-learn": sklearn.__version__,
        },
        "variants": parameters,
        "outputs": outputs,
        "figures": images,
        "checks": "finite values, customer alignment, mean/std, inverse transform, CSV roundtrip and unchanged source passed",
        "selection": "No variant selected before clustering experiments",
    }
    (metrics / "clustering_feature_config.json").write_text(
        json.dumps(config, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {"customers": len(rfm), "outputs": outputs, "checks": config["checks"]}, indent=2
        )
    )
    return tables, config


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/processed/customer_rfm.csv"))
    run(parser.parse_args().input)
