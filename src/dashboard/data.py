"""Load saved results without training models or changing pipeline outputs."""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
METRICS = "results/metrics/"
GROUPS = {
    "all": "Toàn bộ giao dịch",
    "known_id": "Khách có định danh",
    "engaged": "Mức mua cao hơn",
    "occasional": "Mức mua thấp hơn",
}


class MissingResult(FileNotFoundError):
    pass


def csv(relative, root=ROOT):
    path = root / relative
    if not path.is_file():
        raise MissingResult(relative)
    return pd.read_csv(
        path,
        dtype={
            "CustomerID": "string",
            "StockCode": "string",
            "antecedent": "string",
            "consequent": "string",
        },
    )


def metadata(relative):
    path = ROOT / relative
    if not path.is_file():
        raise MissingResult(relative)
    return json.loads(path.read_text(encoding="utf-8"))


def product_names():
    frame = csv(METRICS + "product_names.csv")
    return frame.set_index("StockCode").Description.to_dict()


def itemset_name(value, names):
    return " + ".join(names.get(code, f"Chưa có tên ({code})") for code in str(value).split())


def named_profiles(config_id):
    frame = csv(METRICS + "clustering_final_comparison_profiles.csv")
    frame = frame.loc[frame.config_id.eq(config_id)].copy()
    if frame.empty:
        raise ValueError("Không tìm thấy cấu hình phân cụm đã chọn.")
    recent = frame.loc[frame.Recency_median.idxmin(), "cluster"]
    frequent = frame.loc[frame.Frequency_median.idxmax(), "cluster"]
    if recent != frequent or len(frame) != 2:
        raise ValueError("Đặc điểm cụm chưa đủ rõ để đặt tên hai phân khúc.")
    frame["Nhóm khách hàng"] = frame.cluster.map(
        lambda c: GROUPS["engaged" if c == recent else "occasional"]
    )
    return frame


def clustering_result(algorithm, k):
    """Select saved log-RFM experiments; never train on slider changes."""
    algorithms = {"K-Means": "kmeans", "Agglomerative": "agglomerative"}
    if algorithm not in algorithms or k not in range(2, 9):
        raise ValueError("Chọn thuật toán hợp lệ và số cụm từ 2 đến 8.")
    config = f"log1p_standardized_{algorithms[algorithm]}_k{k}"
    experiments = csv(METRICS + "clustering_experiments.csv")
    selected = experiments.loc[experiments.config_id.eq(config)]
    if len(selected) != 1:
        raise ValueError("Chưa có kết quả thực nghiệm cho cấu hình đã chọn.")
    profiles = csv(METRICS + "clustering_cluster_profiles.csv")
    profiles = profiles.loc[profiles.config_id.eq(config)].sort_values("cluster").copy()
    if len(profiles) != k or profiles.customers.sum() != selected.iloc[0].customers:
        raise ValueError("Bảng đặc điểm cụm không khớp cấu hình thực nghiệm.")
    if k == 2 and algorithm == "K-Means":
        profiles = named_profiles(config)
        profiles["Nhóm khách hàng"] = profiles.apply(
            lambda row: f"Cụm {int(row.cluster)} — {row['Nhóm khách hàng']}", axis=1
        )
    else:
        profiles["Nhóm khách hàng"] = profiles.cluster.map(lambda c: f"Cụm {int(c)}")
    return config, selected.iloc[0], profiles


def customers(root=ROOT, config_id="log1p_standardized_kmeans_k2"):
    """Read a complete saved RFM/labels pair, including Evaluation reproductions.

    Never manufacture labels, refit a model, or mix an incomplete original pair
    with files from a different run. Check profiles against the displayed results.
    """
    from src.association.segments import load_segments, name_segments
    from src.clustering.rfm import validate_rfm

    if config_id not in ("log1p_standardized_kmeans_k2", "log1p_standardized_agglomerative_k2"):
        raise ValueError("Cấu hình tra cứu khách hàng chưa được hỗ trợ.")
    original = (
        root / "data/processed/customer_rfm.csv",
        root / "data/processed/customer_segments.csv",
    )
    evaluated = (
        root / "data/processed/evaluation/customer_rfm.csv",
        root / f"data/processed/evaluation/{config_id}/segments.csv",
    )
    pair = (
        original
        if config_id.endswith("_kmeans_k2") and all(p.is_file() for p in original)
        else evaluated
    )
    if not all(p.is_file() for p in pair):
        raise MissingResult("customer_rfm.csv / customer_segments.csv")
    rfm = csv(pair[0], root)
    validate_rfm(rfm)
    path = pair[1]
    segments = load_segments(path)
    names = name_segments(segments, rfm)
    merged = rfm.merge(segments, on="CustomerID", validate="one_to_one")
    if len(merged) != len(rfm):
        raise ValueError("RFM và nhãn phân khúc không có cùng danh sách khách hàng.")
    expected = csv(METRICS + "clustering_final_comparison_profiles.csv", root)
    expected = expected.loc[expected.config_id.eq(config_id)].set_index("cluster")
    actual = merged.groupby("cluster")[["Recency", "Frequency", "Monetary"]].median()
    for feature in actual:
        try:
            pd.testing.assert_series_equal(
                actual[feature].sort_index(),
                expected[f"{feature}_median"].sort_index(),
                check_names=False,
                check_dtype=False,
                rtol=1e-8,
                atol=1e-6,
            )
        except AssertionError as exc:
            raise ValueError("Dữ liệu khách hàng không khớp đặc điểm phân cụm đã lưu.") from exc
    if merged.groupby("cluster").size().to_dict() != expected.customers.to_dict():
        raise ValueError("Số khách không khớp bảng kết quả phân cụm.")
    merged["group"] = merged.cluster.map(names)
    return merged


def rules():
    return csv(METRICS + "cluster_association/rules_relative.csv")


def filter_rules(frame, group, basket, support=0.01, confidence=0.5, lift=1):
    """Match whole antecedents, never substrings or partial multi-item premises."""
    selected = set(basket)
    match = frame.antecedent.map(lambda value: set(str(value).split()) <= selected)
    return (
        frame.loc[
            frame.group.eq(group)
            & match
            & frame.support.ge(support)
            & frame.confidence.ge(confidence)
            & frame.lift.ge(lift)
        ]
        .sort_values(["confidence", "count"], ascending=False)
        .copy()
    )


def comparison():
    frame = csv("results/evaluation/team_audit/rules_union_all_scopes.csv")
    frame["antecedent"] = frame.antecedents.map(lambda s: " ".join(sorted(json.loads(s))))
    frame["consequent"] = frame.consequents.map(lambda s: " ".join(sorted(json.loads(s))))
    return frame
