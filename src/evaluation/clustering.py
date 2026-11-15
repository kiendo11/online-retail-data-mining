"""Rebuild from raw CSV and audit all saved clustering metrics without overwriting them."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score, silhouette_samples
from threadpoolctl import threadpool_limits

from src.data.preprocessing import load_raw, clean_transactions, validate_clean
from src.clustering.rfm import build_rfm
from src.clustering.features import prepare_features, FEATURES
from src.clustering.experiments import fit_model, evaluate, cluster_profiles


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def aligned_profile_check(actual, expected):
    """Compare profiles without assuming numerical labels have semantic meaning."""
    cols = ["customers", "customer_share"] + [
        f"{f}_{s}" for f in FEATURES for s in ["mean", "median"]
    ]
    a, b = actual[cols].to_numpy(float), expected[cols].to_numpy(float)
    if a.shape != b.shape:
        return False
    cost = np.abs(a[:, None, :] - b[None, :, :]) / np.maximum(1, np.abs(b[None, :, :]))
    rows, columns = linear_sum_assignment(cost.sum(axis=2))
    return bool(np.allclose(a[rows], b[columns], rtol=1e-7, atol=1e-7))


def run(raw_path, root=Path(".")):
    root = Path(root)
    source = root / "results/metrics"
    out = root / "results/evaluation"
    out.mkdir(parents=True, exist_ok=True)
    saved = pd.read_csv(source / "clustering_experiments.csv")
    profiles = pd.read_csv(source / "clustering_cluster_profiles.csv")
    config = json.loads((source / "clustering_experiment_config.json").read_text())
    selection = json.loads((source / "clustering_selection.json").read_text())
    data_config = json.loads((source / "data_profile.json").read_text())
    if digest(raw_path) != data_config["input_sha256"]:
        raise ValueError(
            "Raw CSV hash differs from the team dataset; do not compare different inputs."
        )
    expected_ids = {
        f"{v}_{a}_k{k}"
        for v in config["variants"]
        for a in ["kmeans", "agglomerative"]
        for k in config["k_values"]
    }
    if saved.config_id.duplicated().any() or set(saved.config_id) != expected_ids:
        raise ValueError("Missing or duplicated experiment configurations")
    # These upstream functions implement these exact settings; reject silent drift.
    if config["kmeans"] != dict(
        init="k-means++", n_init=20, random_state=42, max_iter=300, tol=1e-4, algorithm="lloyd"
    ):
        raise ValueError("Unsupported K-Means settings; update audit explicitly")
    if config["agglomerative"] != dict(linkage="ward", metric="euclidean"):
        raise ValueError("Unsupported Agglomerative settings")
    clean, _, _ = clean_transactions(load_raw(raw_path, data_config["encoding"]))
    validate_clean(clean)
    rfm, _ = build_rfm(clean)
    tables, _ = prepare_features(rfm)
    rows, labels_by_id, seeds, details_rows = [], {}, [], []
    with threadpool_limits(limits=1):
        for row in saved.itertuples():
            values = tables[row.variant][FEATURES].to_numpy(float)
            labels, details = fit_model(values, row.algorithm, int(row.k))
            scores, _ = evaluate(values, labels)
            actual_profile = cluster_profiles(rfm, labels)
            profile_ok = aligned_profile_check(
                actual_profile, profiles[profiles.config_id == row.config_id]
            )
            metrics_ok = all(
                np.isclose(value, getattr(row, metric), rtol=1e-7, atol=1e-8)
                for metric, value in scores.items()
            )
            ok = (
                profile_ok
                and metrics_ok
                and len(rfm) == row.customers
                and not details["warnings"]
                and not details["hit_iteration_limit"]
            )
            rows.append(
                dict(
                    config_id=row.config_id,
                    **scores,
                    metrics_match=metrics_ok,
                    profiles_match=profile_ok,
                    warnings=details["warnings"],
                    hit_iteration_limit=details["hit_iteration_limit"],
                    passed=ok,
                )
            )
            labels_by_id[row.config_id] = labels
        selected = selection["selected_config_id"]
        alternative = selection["alternative_config_id"]
        variant = saved.set_index("config_id").loc[selected, "variant"]
        values = tables[variant][FEATURES].to_numpy(float)
        labels = labels_by_id[selected]
        for seed in config["seed_check"]["seeds"]:
            candidate, _ = fit_model(values, "kmeans", int(selection["k"]), int(seed))
            seeds.append(dict(seed=seed, ari_to_seed42=adjusted_rand_score(labels, candidate)))
        samples = silhouette_samples(values, labels)
        for label in np.unique(labels):
            s = samples[labels == label]
            details_rows.append(
                dict(
                    cluster=int(label),
                    customers=len(s),
                    silhouette_mean=s.mean(),
                    silhouette_median=np.median(s),
                    negative_silhouette_count=int((s < 0).sum()),
                    negative_silhouette_share=float((s < 0).mean()),
                )
            )
    audit = pd.DataFrame(rows)
    audit.to_csv(out / "clustering_reproduction.csv", index=False)
    pd.DataFrame(seeds).to_csv(out / "seed_stability_recomputed.csv", index=False)
    pd.DataFrame(details_rows).to_csv(out / "cluster_silhouette_diagnostics.csv", index=False)
    # Keep freshly reproduced labels local, not in the deliverable or Git.
    local = root / "data/processed/evaluation"
    local.mkdir(parents=True, exist_ok=True)
    rfm[["CustomerID"]].assign(cluster=labels).to_csv(local / "customer_segments.csv", index=False)
    clean.to_csv(local / "cleaned_transactions.csv", index=False)
    cross = pd.crosstab(labels, labels_by_id[alternative])
    ri, ci = linear_sum_assignment(-cross.to_numpy())
    agreement = int(cross.to_numpy()[ri, ci].sum())
    ari = adjusted_rand_score(labels, labels_by_id[alternative])
    overlap_ok = agreement == selection["agreement_count"] and np.isclose(
        ari, selection["ari_between_algorithms"]
    )
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for label in np.unique(labels):
        axes[0].hist(samples[labels == label], bins=35, alpha=0.6, label=f"Cluster {label}")
    axes[0].axvline(0, color="black", linestyle="--")
    axes[0].set(
        xlabel="Individual silhouette",
        ylabel="Customers",
        title="Selected K-Means: boundary diagnostics",
    )
    axes[0].legend()
    axes[1].bar(
        [str(x["cluster"]) for x in details_rows],
        [x["negative_silhouette_share"] * 100 for x in details_rows],
    )
    axes[1].set(
        xlabel="Cluster ID (arbitrary)",
        ylabel="Customers with silhouette < 0 (%)",
        title="Potential boundary overlap; not ground-truth errors",
    )
    fig.tight_layout()
    fig.savefig(out / "silhouette_diagnostics.png", dpi=180)
    plt.close(fig)
    summary = dict(
        status="passed" if audit.passed.all() and overlap_ok else "mismatch",
        raw_sha256=digest(raw_path),
        clean_rows=len(clean),
        customers=len(rfm),
        configurations=len(audit),
        configurations_passed=int(audit.passed.sum()),
        selected_config=selected,
        ari_between_algorithms=float(ari),
        agreement_count=agreement,
        overlap_matches=bool(overlap_ok),
        negative_silhouette_count=int((samples < 0).sum()),
        seed_ari_min=float(min(x["ari_to_seed42"] for x in seeds)),
        versions=dict(
            python=platform.python_version(),
            pandas=pd.__version__,
            numpy=np.__version__,
            sklearn=sklearn.__version__,
        ),
        source_versions=config["versions"],
        input_sha256={p.name: digest(p) for p in sorted(source.glob("clustering_*.csv"))},
        scope="Full-data descriptive evaluation; no temporal, bootstrap, predictive or business validation.",
        association_status="see overall_status.json and team_audit/status.json",
        integrated_status="see overall_status.json and team_audit/status.json",
    )
    (out / "evaluation_status.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if summary["status"] != "passed":
        raise RuntimeError(
            "Reproduction differs; inspect clustering_reproduction.csv before reporting results"
        )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw/Online_Retail.csv"))
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    run(args.raw, args.root)
