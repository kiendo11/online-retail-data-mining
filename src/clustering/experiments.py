"""Compare K-Means and Ward clustering on both saved RFM feature variants."""

import argparse
import hashlib
import json
import platform
from pathlib import Path
from time import perf_counter
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
    adjusted_rand_score,
)
from threadpoolctl import threadpool_limits

from src.clustering.features import FEATURES, prepare_features


METRICS = Path("results/metrics")
VARIANTS = ["standardized", "log1p_standardized"]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_inputs():
    """Reject stale config, changed features, duplicate IDs and misalignment."""
    config_path = METRICS / "clustering_feature_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    rfm_path = Path(config["input"])
    hashes = {config_path.as_posix(): sha256(config_path), rfm_path.as_posix(): sha256(rfm_path)}
    if hashes[rfm_path.as_posix()] != config["input_sha256"] or config["features"] != FEATURES:
        raise ValueError("Feature config is stale; rerun src.clustering.features")
    rfm = pd.read_csv(rfm_path, dtype={"CustomerID": "string"})
    expected, parameters = prepare_features(rfm)
    if len(rfm) != config["customers"]:
        raise ValueError("Customer count differs from feature config")
    tables = {}
    for variant in VARIANTS:
        path = Path(config["outputs"][variant])
        table = pd.read_csv(path, dtype={"CustomerID": "string"})
        pd.testing.assert_frame_equal(
            table, expected[variant], check_exact=False, rtol=1e-10, atol=1e-12
        )
        for key in ["mean", "scale"]:
            np.testing.assert_allclose(
                config["variants"][variant][key], parameters[variant][key], rtol=1e-10
            )
        tables[variant] = table
        hashes[path.as_posix()] = sha256(path)
    return rfm, tables, hashes


def evaluate(values, labels):
    """All customers, Euclidean silhouette; metrics have their own timer."""
    start = perf_counter()
    scores = {
        "silhouette": float(silhouette_score(values, labels, metric="euclidean")),
        "davies_bouldin": float(davies_bouldin_score(values, labels)),
        "calinski_harabasz": float(calinski_harabasz_score(values, labels)),
    }
    if not np.isfinite(list(scores.values())).all():
        raise ValueError("Non-finite evaluation metric")
    return scores, perf_counter() - start


def fit_model(values, algorithm, k, seed=42):
    model = (
        KMeans(
            n_clusters=k,
            init="k-means++",
            n_init=20,
            random_state=seed,
            max_iter=300,
            tol=1e-4,
            algorithm="lloyd",
        )
        if algorithm == "kmeans"
        else AgglomerativeClustering(n_clusters=k, linkage="ward", metric="euclidean")
    )
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        start = perf_counter()
        labels = model.fit_predict(values)
        elapsed = perf_counter() - start
    if len(np.unique(labels)) != k:
        raise ValueError(f"{algorithm}: expected {k} clusters")
    details = {
        "fit_seconds": elapsed,
        "warnings": "; ".join(str(item.message) for item in captured),
        "n_iter": int(model.n_iter_) if algorithm == "kmeans" else None,
        "hit_iteration_limit": bool(model.n_iter_ >= 300) if algorithm == "kmeans" else False,
        "inertia": float(model.inertia_) if algorithm == "kmeans" else None,
    }
    return labels, details


def cluster_profiles(rfm, labels):
    frame = rfm.assign(cluster=labels)
    grouped = frame.groupby("cluster")
    profiles = grouped[FEATURES].agg(["mean", "median"])
    profiles.columns = ["_".join(column) for column in profiles.columns]
    profiles.insert(0, "customers", grouped.size())
    profiles.insert(1, "customer_share", grouped.size() / len(rfm))
    return profiles.reset_index()


def save_figures(metrics, profiles, candidates):
    figures = Path("results/figures")
    figures.mkdir(parents=True, exist_ok=True)
    paths = []

    def save(fig, name):
        fig.tight_layout()
        for extension in ["png", "svg"]:
            path = figures / f"clustering_{name}.{extension}"
            fig.savefig(path, dpi=300)
            paths.append(path.as_posix())
        plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    for row, variant in enumerate(VARIANTS):
        for col, (metric, direction) in enumerate(
            [("silhouette", "higher"), ("davies_bouldin", "lower"), ("calinski_harabasz", "higher")]
        ):
            ax = axes[row, col]
            for algorithm, group in metrics[metrics.variant == variant].groupby("algorithm"):
                ax.plot(group.k, group[metric], marker="o", label=algorithm)
            ax.set(
                title=f"{variant}\n{metric} ({direction} is favorable)",
                xlabel="Number of clusters k",
                ylabel=metric,
            )
            ax.legend()
    fig.suptitle("Internal metrics on all customers; feature spaces differ across rows")
    save(fig, "experiment_metrics")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for ax, variant in zip(axes, VARIANTS):
        for algorithm, group in metrics[metrics.variant == variant].groupby("algorithm"):
            ax.plot(group.k, group.fit_seconds, marker="o", label=algorithm)
        ax.set(
            title=variant,
            xlabel="Number of clusters k",
            ylabel="Fit time (seconds; excludes metrics)",
        )
        ax.legend()
    fig.suptitle("Single-run fit times; one computational thread; not a benchmark")
    save(fig, "experiment_times")

    fig, axes = plt.subplots(len(candidates), 4, figsize=(16, 3 * len(candidates)), squeeze=False)
    for row, candidate in enumerate(candidates.itertuples()):
        group = profiles[profiles.config_id == candidate.config_id]
        axes[row, 0].bar(group.cluster.astype(str), group.customers)
        axes[row, 0].set(
            title=f"{candidate.config_id}\nCluster sizes",
            xlabel="Cluster ID (arbitrary)",
            ylabel="Customers",
        )
        for col, feature in enumerate(FEATURES, 1):
            axes[row, col].bar(group.cluster.astype(str), group[f"{feature}_median"])
            axes[row, col].set(
                title=f"{feature}: original median",
                xlabel="Cluster ID (arbitrary)",
                ylabel={
                    "Recency": "Days",
                    "Frequency": "Distinct invoices",
                    "Monetary": "Purchase value",
                }[feature],
            )
    fig.suptitle(
        "Exploratory candidates: highest silhouette within each variant/algorithm; not final selections"
    )
    save(fig, "candidate_profiles")
    return paths


def run(k_values=range(2, 9)):
    k_values = sorted(set(k_values))
    rfm, tables, hashes = load_inputs()
    if not k_values or any(k < 2 or k >= len(rfm) for k in k_values):
        raise ValueError("Each k must be between 2 and n_customers - 1")
    rows, profiles, assignments, stability = [], [], [], []
    baseline = {}
    # Limit BLAS/OpenMP threads for reproducible computational conditions.
    with threadpool_limits(limits=1):
        for variant, table in tables.items():
            values = table[FEATURES].to_numpy(dtype=float)
            for algorithm in ["kmeans", "agglomerative"]:
                for k in k_values:
                    config_id = f"{variant}_{algorithm}_k{k}"
                    labels, details = fit_model(values, algorithm, k)
                    scores, score_seconds = evaluate(values, labels)
                    profile = cluster_profiles(rfm, labels)
                    rows.append(
                        dict(
                            config_id=config_id,
                            variant=variant,
                            algorithm=algorithm,
                            k=k,
                            customers=len(rfm),
                            seed=42 if algorithm == "kmeans" else None,
                            **scores,
                            **details,
                            metric_seconds=score_seconds,
                            min_cluster_size=int(profile.customers.min()),
                            max_cluster_size=int(profile.customers.max()),
                        )
                    )
                    profiles.append(
                        profile.assign(
                            config_id=config_id, variant=variant, algorithm=algorithm, k=k
                        )
                    )
                    assignments.append(
                        pd.DataFrame(
                            {
                                "config_id": config_id,
                                "CustomerID": rfm.CustomerID,
                                "cluster": labels,
                            }
                        )
                    )
                    baseline[config_id] = labels
                    print(
                        f"{config_id}: silhouette={scores['silhouette']:.4f}, min_size={profile.customers.min()}",
                        flush=True,
                    )
        metrics = pd.DataFrame(rows)
        # A reproducible shortlist for inspection only, not an automatic winner.
        candidates = (
            metrics.sort_values(["silhouette", "k"], ascending=[False, True])
            .groupby(["variant", "algorithm"], sort=False)
            .head(1)
        )
        for candidate in candidates[candidates.algorithm == "kmeans"].itertuples():
            values = tables[candidate.variant][FEATURES].to_numpy(dtype=float)
            for seed in [0, 21, 84]:
                labels, details = fit_model(values, "kmeans", candidate.k, seed)
                scores, seconds = evaluate(values, labels)
                stability.append(
                    dict(
                        config_id=candidate.config_id,
                        seed=seed,
                        **scores,
                        **details,
                        metric_seconds=seconds,
                        ari_to_seed42=float(
                            adjusted_rand_score(baseline[candidate.config_id], labels)
                        ),
                    )
                )

    all_profiles = pd.concat(profiles, ignore_index=True)
    all_assignments = pd.concat(assignments, ignore_index=True)
    for path, digest in hashes.items():
        if sha256(path) != digest:
            raise ValueError(f"Input changed during experiments: {path}")
    METRICS.mkdir(parents=True, exist_ok=True)
    outputs = {
        "metrics": (METRICS / "clustering_experiments.csv", metrics),
        "profiles": (METRICS / "clustering_cluster_profiles.csv", all_profiles),
        "candidates": (METRICS / "clustering_candidates.csv", candidates),
        "stability": (METRICS / "clustering_seed_stability.csv", pd.DataFrame(stability)),
        "assignments": (Path("data/processed/clustering_assignments.csv"), all_assignments),
    }
    for path, frame in outputs.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)
    exported = pd.read_csv(outputs["assignments"][0], dtype={"CustomerID": "string"})
    pd.testing.assert_frame_equal(all_assignments, exported)
    figures = save_figures(metrics, all_profiles, candidates)
    config = {
        "input_sha256": hashes,
        "customers": len(rfm),
        "features": FEATURES,
        "k_values": k_values,
        "variants": VARIANTS,
        "kmeans": dict(
            init="k-means++", n_init=20, random_state=42, max_iter=300, tol=1e-4, algorithm="lloyd"
        ),
        "agglomerative": dict(linkage="ward", metric="euclidean"),
        "silhouette": "Euclidean, entire customer set, no sampling",
        "fit_threads": 1,
        "timing": "single-run perf_counter; model fit and metrics timed separately; excludes I/O and plots",
        "candidate_policy": "highest silhouette per variant/algorithm; smaller k breaks ties; inspection shortlist only",
        "seed_check": dict(
            seeds=[0, 21, 84],
            reference_seed=42,
            metric="adjusted Rand index",
            scope="shortlisted K-Means in each variant",
        ),
        "versions": dict(
            python=platform.python_version(),
            pandas=pd.__version__,
            numpy=np.__version__,
            sklearn=sklearn.__version__,
        ),
        "outputs": {name: path.as_posix() for name, (path, _) in outputs.items()},
        "figures": figures,
        "final_selection": None,
        "limitations": [
            "Internal metrics in different feature spaces do not establish business utility.",
            "Cluster IDs are arbitrary and cannot be matched by number across configurations.",
            "Seed stability does not measure stability over time or data resampling.",
        ],
    }
    (METRICS / "clustering_experiment_config.json").write_text(
        json.dumps(config, indent=2), encoding="utf-8"
    )
    print(
        f"Completed {len(metrics)} configurations and {len(stability)} additional seed checks.",
        flush=True,
    )
    return metrics, all_profiles, config


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", nargs="+", type=int, default=list(range(2, 9)))
    run(parser.parse_args().k)
