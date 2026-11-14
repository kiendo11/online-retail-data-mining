"""Compare log-RFM k=2 partitions and export the documented final selection."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from threadpoolctl import threadpool_limits

from src.clustering.experiments import load_inputs, cluster_profiles, fit_model, sha256
from src.clustering.features import FEATURES


SELECTED = "log1p_standardized_kmeans_k2"
ALTERNATIVE = "log1p_standardized_agglomerative_k2"
METRICS = Path("results/metrics")


def compare_partitions(rfm, assignments):
    """Align cluster IDs by maximum overlap, never by numerical label identity."""
    aligned = rfm.copy()
    for name, config_id in [("kmeans", SELECTED), ("agglomerative", ALTERNATIVE)]:
        subset = assignments.loc[assignments.config_id == config_id, ["CustomerID", "cluster"]]
        if subset.CustomerID.duplicated().any() or set(subset.CustomerID) != set(rfm.CustomerID):
            raise ValueError(f"Invalid customer coverage: {config_id}")
        if set(subset.cluster) != {0, 1}:
            raise ValueError("Expected exactly labels 0 and 1 for k=2")
        aligned = aligned.merge(
            subset.rename(columns={"cluster": name}), on="CustomerID", validate="one_to_one"
        )
    cross = pd.crosstab(aligned.kmeans, aligned.agglomerative).reindex(
        index=[0, 1], columns=[0, 1], fill_value=0
    )
    rows, cols = linear_sum_assignment(-cross.to_numpy())
    mapping = {int(col): int(row) for row, col in zip(rows, cols)}
    aligned["agglomerative_aligned"] = aligned.agglomerative.map(mapping)
    aligned["agreement"] = np.where(
        aligned.kmeans == aligned.agglomerative_aligned, "agree", "disagree"
    )
    flows = (
        aligned.groupby(["kmeans", "agglomerative", "agglomerative_aligned", "agreement"])
        .agg(
            customers=("CustomerID", "size"),
            **{f"{f}_{stat}": (f, stat) for f in FEATURES for stat in ["mean", "median"]},
        )
        .reset_index()
    )
    flows["customer_share"] = flows.customers / len(rfm)
    return aligned, cross, flows, mapping


def make_figures(profiles, cross, flows):
    paths = []

    def save(fig, name):
        fig.tight_layout()
        for extension in ["png", "svg"]:
            path = Path("results/figures") / f"clustering_final_{name}.{extension}"
            path.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(path, dpi=300)
            paths.append(path.as_posix())
        plt.close(fig)

    fig, axes = plt.subplots(2, 4, figsize=(15, 7))
    for row, config_id in enumerate([SELECTED, ALTERNATIVE]):
        group = profiles[profiles.config_id == config_id]
        axes[row, 0].bar(group.cluster.astype(str), group.customers)
        axes[row, 0].set(
            title=f"{config_id}\nCluster sizes", xlabel="Original cluster ID", ylabel="Customers"
        )
        for col, f in enumerate(FEATURES, 1):
            x = np.arange(len(group))
            axes[row, col].bar(x - 0.18, group[f"{f}_mean"], width=0.36, label="Mean")
            axes[row, col].bar(x + 0.18, group[f"{f}_median"], width=0.36, label="Median")
            axes[row, col].set(
                xticks=x,
                xticklabels=group.cluster.astype(str),
                title=f,
                xlabel="Original cluster ID",
                ylabel={
                    "Recency": "Days",
                    "Frequency": "Distinct invoices",
                    "Monetary": "Purchase value",
                }[f],
            )
            axes[row, col].legend()
    fig.suptitle("Log-RFM k=2: original-unit profiles; IDs across algorithms are arbitrary")
    save(fig, "profiles")
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(cross.to_numpy(), cmap="Blues")
    for i in range(2):
        for j in range(2):
            ax.text(
                j,
                i,
                str(cross.iloc[i, j]),
                ha="center",
                va="center",
                color="black",
                bbox=dict(facecolor="white", alpha=0.8, edgecolor="none"),
            )
    ax.set(
        xticks=[0, 1],
        yticks=[0, 1],
        xlabel="Agglomerative original cluster ID",
        ylabel="K-Means original cluster ID",
        title="Same customers: cross-tabulation (counts)",
    )
    save(fig, "overlap")
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    labels = [
        f"KM{r.kmeans} / AG{r.agglomerative}\n{r.agreement} (n={r.customers})"
        for r in flows.itertuples()
    ]
    for ax, f in zip(axes, FEATURES):
        ax.bar(np.arange(len(flows)), flows[f"{f}_median"])
        ax.set(
            xticks=np.arange(len(flows)),
            xticklabels=labels,
            title=f"{f}: original median",
            ylabel={
                "Recency": "Days",
                "Frequency": "Distinct invoices",
                "Monetary": "Purchase value",
            }[f],
        )
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("Customer overlap groups; agreement after maximum-overlap label alignment")
    save(fig, "overlap_profiles")
    return paths


def run():
    rfm, tables, _ = load_inputs()
    experiment_path = METRICS / "clustering_experiment_config.json"
    experiment = json.loads(experiment_path.read_text(encoding="utf-8"))
    for path, digest in experiment["input_sha256"].items():
        if sha256(path) != digest:
            raise ValueError(f"Stale experiment input: {path}")
    metrics = pd.read_csv(METRICS / "clustering_experiments.csv")
    assignments_path = Path(experiment["outputs"]["assignments"])
    assignments = pd.read_csv(assignments_path, dtype={"CustomerID": "string"})
    aligned, cross, flows, mapping = compare_partitions(rfm, assignments)
    # Refit both candidates to verify saved labels actually match their config.
    with threadpool_limits(limits=1):
        values = tables["log1p_standardized"][FEATURES].to_numpy(dtype=float)
        for algorithm in ["kmeans", "agglomerative"]:
            labels, details = fit_model(values, algorithm, 2)
            if details["warnings"] or details["hit_iteration_limit"]:
                raise ValueError(f"Fit warning during verification: {details}")
            expected = aligned.set_index("CustomerID").loc[rfm.CustomerID, algorithm].to_numpy()
            if adjusted_rand_score(labels, expected) != 1:
                raise ValueError("Saved assignments differ from refitted candidate")
    profiles = []
    for algorithm, config_id in [("kmeans", SELECTED), ("agglomerative", ALTERNATIVE)]:
        profile = cluster_profiles(
            aligned[["CustomerID"] + FEATURES], aligned[algorithm].to_numpy()
        )
        totals = aligned.groupby(algorithm).Monetary.sum()
        profile["monetary_total"] = profile.cluster.map(totals)
        profile["monetary_share"] = profile.monetary_total / aligned.Monetary.sum()
        profiles.append(profile.assign(config_id=config_id))
    profiles = pd.concat(profiles, ignore_index=True)
    selected_metrics = metrics.set_index("config_id").loc[[SELECTED, ALTERNATIVE]].reset_index()
    stability = pd.read_csv(METRICS / "clustering_seed_stability.csv")
    seed_min = float(stability.loc[stability.config_id == SELECTED, "ari_to_seed42"].min())
    if not np.isfinite(seed_min):
        raise ValueError("Missing seed stability evidence")
    for name, table in [
        ("comparison_profiles", profiles),
        ("comparison_metrics", selected_metrics),
        ("overlap_groups", flows),
    ]:
        table.to_csv(METRICS / f"clustering_final_{name}.csv", index=False)
    cross.to_csv(METRICS / "clustering_final_crosstab.csv")
    output = Path("data/processed/customer_segments.csv")
    segments = (
        aligned[["CustomerID", "kmeans"]]
        .rename(columns={"kmeans": "cluster"})
        .sort_values("CustomerID")
        .reset_index(drop=True)
    )
    segments.to_csv(output, index=False)
    exported = pd.read_csv(output, dtype={"CustomerID": "string"})
    pd.testing.assert_frame_equal(segments, exported)
    if (
        len(exported) != len(rfm)
        or exported.CustomerID.duplicated().any()
        or exported.isna().any().any()
    ):
        raise ValueError("Invalid segment handoff")
    figures = make_figures(profiles, cross, flows)
    summary = {
        "selected_config_id": SELECTED,
        "alternative_config_id": ALTERNATIVE,
        "algorithm": "KMeans",
        "variant": "log1p_standardized",
        "k": 2,
        "model_parameters": dict(n_clusters=2, **experiment["kmeans"]),
        "features": FEATURES,
        "customers": len(rfm),
        "label_mapping_agglomerative_to_kmeans": mapping,
        "agreement_count": int((aligned.agreement == "agree").sum()),
        "disagreement_count": int((aligned.agreement == "disagree").sum()),
        "agreement_share": float((aligned.agreement == "agree").mean()),
        "ari_between_algorithms": float(adjusted_rand_score(aligned.kmeans, aligned.agglomerative)),
        "min_seed_ari_to_seed42": seed_min,
        "decision": "Project choice for broad customer segmentation; not a universal metric winner.",
        "reasons": [
            "Log variants reduce extreme-value dominance while retaining every customer.",
            "Within log-RFM, k=2 has the best silhouette, Davies-Bouldin and Calinski-Harabasz among tested k for each algorithm.",
            "K-Means has higher Calinski-Harabasz; Agglomerative has slightly higher silhouette and lower Davies-Bouldin.",
            "K-Means original-unit RFM profiles separate recent/frequent/higher-value purchases from less recent/lower-frequency/lower-value purchases.",
            "The tested K-Means partition is highly stable across the additional initialization seeds.",
            "Both substantial K-Means groups are suitable for exploratory within-segment association analysis; no downstream rule utility has been measured.",
        ],
        "limitations": [
            "Only three RFM features, one observation window; monetary is not net of returns.",
            "No known customer labels or business outcome validation; no causal claims.",
            "Seed checks do not establish temporal or resampling stability.",
            "Algorithm disagreement indicates a non-unique segment boundary.",
            "Small clusters are not inherently invalid; more detailed k may suit other objectives.",
        ],
        "input_sha256": {
            **experiment["input_sha256"],
            experiment_path.as_posix(): sha256(experiment_path),
            assignments_path.as_posix(): sha256(assignments_path),
            (METRICS / "clustering_experiments.csv").as_posix(): sha256(
                METRICS / "clustering_experiments.csv"
            ),
            (METRICS / "clustering_seed_stability.csv").as_posix(): sha256(
                METRICS / "clustering_seed_stability.csv"
            ),
        },
        "output": output.as_posix(),
        "output_sha256": sha256(output),
        "figures": figures,
        "checks": "input hashes, full customer coverage, candidate refits, CSV roundtrip passed",
        "versions": experiment["versions"],
    }
    (METRICS / "clustering_selection.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "selected_config_id",
                    "customers",
                    "agreement_count",
                    "disagreement_count",
                    "ari_between_algorithms",
                    "output",
                    "checks",
                ]
            },
            indent=2,
        )
    )
    return summary


if __name__ == "__main__":
    run()
