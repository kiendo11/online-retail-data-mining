"""Add metrics covered in the supplied course without changing team algorithms."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from threadpoolctl import threadpool_limits
from src.clustering.features import prepare_features, FEATURES

OUT = Path("results/evaluation/course_metrics")
LOCAL = Path("data/processed/evaluation")


def dunn_index(values, labels, block_size=256):
    """Course definition: min intercluster distance / max intracluster diameter.

    Exact Euclidean distances are evaluated in blocks to avoid an n-by-n matrix.
    The result is sensitive to outliers and boundary pairs, as noted in Chap8.
    """
    values = np.asarray(values, dtype=float)
    labels = np.asarray(labels)
    if values.ndim != 2 or len(values) != len(labels) or not np.isfinite(values).all():
        raise ValueError("Finite aligned feature matrix and labels required")
    if len(np.unique(labels)) < 2 or block_size < 1:
        raise ValueError("At least two clusters and a positive block size required")
    minimum, diameter = np.inf, 0.0
    for start in range(0, len(values), block_size):
        stop = min(start + block_size, len(values))
        distances = cdist(values[start:stop], values, metric="euclidean")
        same = labels[start:stop, None] == labels[None, :]
        if same.any():
            diameter = max(diameter, float(distances[same].max()))
        if (~same).any():
            minimum = min(minimum, float(distances[~same].min()))
    if diameter <= 0 or not np.isfinite(minimum):
        raise ValueError("Dunn is undefined when all within-cluster diameters are zero")
    return dict(
        min_intercluster_distance=minimum,
        max_intracluster_diameter=diameter,
        dunn=minimum / diameter,
    )


def interestingness(frame):
    """Compute Kulczynski/IR and null counts from independently recounted baskets."""
    cols = ["n_baskets", "antecedent_count", "consequent_count", "joint_count"]
    if not set(cols) <= set(frame):
        raise ValueError("Missing basket counts")
    counts = frame[cols].to_numpy(float)
    if not np.isfinite(counts).all() or not np.equal(counts, np.floor(counts)).all():
        raise ValueError("Counts must be finite integers")
    n, a, b, ab = counts.T
    null = n - a - b + ab
    if (
        (n <= 0).any()
        or (counts < 0).any()
        or (a > n).any()
        or (b > n).any()
        or (ab > np.minimum(a, b)).any()
        or (null < 0).any()
    ):
        raise ValueError("Inconsistent contingency counts")
    out = frame.copy()
    with np.errstate(divide="ignore", invalid="ignore"):
        forward = np.where(a > 0, ab / a, np.nan)
        reverse = np.where(b > 0, ab / b, np.nan)
        out["kulczynski"] = 0.5 * (forward + reverse)
        union = a + b - ab
        out["imbalance_ratio"] = np.where(union > 0, np.abs(a - b) / union, np.nan)
    out["reverse_confidence"] = reverse
    out["null_count"] = null.astype("int64")
    out["null_share"] = null / n
    return out


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    rfm = pd.read_csv(LOCAL / "customer_rfm.csv", dtype={"CustomerID": "string"})
    tables, _ = prepare_features(rfm)
    table = tables["log1p_standardized"]
    values = table[FEATURES].to_numpy(float)
    scores = []
    partition_sse = None
    selected_labels = None
    for algorithm in ["kmeans", "agglomerative"]:
        cid = f"log1p_standardized_{algorithm}_k2"
        part = pd.read_csv(LOCAL / cid / "segments.csv", dtype={"CustomerID": "string"})
        if part.CustomerID.duplicated().any() or set(part.CustomerID) != set(table.CustomerID):
            raise ValueError("Invalid segment coverage")
        labels = part.set_index("CustomerID").loc[table.CustomerID, "cluster"].to_numpy()
        if pd.isna(labels).any():
            raise ValueError("Missing cluster labels")
        score = dunn_index(values, labels)
        score.update(config_id=cid, algorithm=algorithm, k=2, customers=len(values))
        scores.append(score)
        if algorithm == "kmeans":
            selected_labels = labels
            partition_sse = float(
                sum(
                    ((values[labels == c] - values[labels == c].mean(axis=0)) ** 2).sum()
                    for c in np.unique(labels)
                )
            )
    dunn = pd.DataFrame(scores)
    dunn.to_csv(OUT / "dunn_indices.csv", index=False)
    experiments = pd.read_csv("results/metrics/clustering_experiments.csv")
    sse = experiments[experiments.algorithm == "kmeans"][
        ["variant", "k", "inertia", "silhouette"]
    ].copy()
    sse = sse.sort_values(["variant", "k"]).rename(columns={"inertia": "sse"})
    sse.to_csv(OUT / "sse_by_k.csv", index=False)
    expected = float(sse[(sse.variant == "log1p_standardized") & (sse.k == 2)].sse.iloc[0])
    config = json.loads(Path("results/metrics/clustering_experiment_config.json").read_text())
    # Inertia uses the fitted centers, which can differ slightly from means of
    # final labels when K-Means stops by tolerance. Do not conflate the two SSEs.
    with threadpool_limits(limits=1):
        model = KMeans(n_clusters=2, **config["kmeans"]).fit(values)
    selected_sse = float(((values - model.cluster_centers_[model.labels_]) ** 2).sum())
    labels_ok = bool(adjusted_rand_score(selected_labels, model.labels_) == 1.0)
    sse_ok = bool(np.isclose(selected_sse, expected, rtol=1e-7, atol=1e-8))
    global_rules = interestingness(
        pd.read_csv("results/evaluation/team_audit/global_rules_recount.csv")
    )
    global_rules.to_csv(OUT / "global_rule_interestingness.csv", index=False)
    union = interestingness(pd.read_csv("results/evaluation/team_audit/rules_union_all_scopes.csv"))
    union.to_csv(OUT / "rule_interestingness_all_scopes.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, (variant, g) in zip(axes, sse.groupby("variant", sort=True)):
        ax.plot(g.k, g.sse, marker="o")
        ax.set(title=variant, xlabel="Number of clusters k", ylabel="SSE in this feature space")
        ax.set_xticks(g.k)
    fig.suptitle("SSE from team exports (k=2..8); no forced elbow conclusion")
    fig.tight_layout()
    fig.savefig(OUT / "sse_elbow.png", dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    axes[0].hist(global_rules.null_share * 100, bins=20, edgecolor="white")
    axes[0].set(
        xlabel="Null transactions for a rule (%)",
        ylabel="Reference rules",
        title="Transactions containing neither A nor B",
    )
    points = axes[1].scatter(
        global_rules.kulczynski,
        global_rules.imbalance_ratio,
        c=global_rules.lift,
        s=15,
        cmap="viridis",
    )
    axes[1].set(
        xlabel="Kulczynski", ylabel="Imbalance ratio", title="Interpret both directions together"
    )
    fig.colorbar(points, ax=axes[1], label="Lift")
    fig.tight_layout()
    fig.savefig(OUT / "null_kulc_ir.png", dpi=180)
    plt.close(fig)
    summary = dict(
        status="passed" if sse_ok and labels_ok else "mismatch",
        customers=len(values),
        selected_sse_recomputed=selected_sse,
        selected_sse_exported=expected,
        selected_sse_matches=sse_ok,
        refitted_partition_matches=labels_ok,
        partition_mean_sse=partition_sse,
        dunn_definition="minimum distance between clusters / maximum diameter within a cluster, Euclidean",
        dunn=dunn[["algorithm", "dunn"]].to_dict("records"),
        reference_rules=len(global_rules),
        null_share_median=float(global_rules.null_share.median()),
        rules_above_90pct_null=int((global_rules.null_share > 0.9).sum()),
        kulczynski_median=float(global_rules.kulczynski.median()),
        imbalance_ratio_median=float(global_rules.imbalance_ratio.median()),
        sources={
            "SSE": "Chap8 slides 19 and 90",
            "Dunn": "Chap8 slide 102",
            "Silhouette": "Chap8 slide 103",
            "null_invariance": "Chap4 slides 41-47",
            "IR": "Chap4 slide 45",
        },
        limitations=[
            "SSE is not compared numerically across feature spaces.",
            "The source grid starts at k=2; an elbow is not assumed to prove k=2.",
            "Dunn uses extreme distances and can be small with boundary overlap or outliers.",
            "These additional measures do not change the selected model or mined rules.",
        ],
    )
    (OUT / "status.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    if not sse_ok or not labels_ok:
        raise RuntimeError("Refitted SSE or partition differs from team export")
    return summary


if __name__ == "__main__":
    run()
