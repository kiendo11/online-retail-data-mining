"""Robustness of the customer-level cluster contrast to another way of splitting customers.

The primary split stays K-Means k=2 on log1p(RFM) (data/processed/customer_segments.csv). Other splits are NOT candidates
to choose from: they only show whether the conclusion survives. The pass criteria below were fixed before running any
alternative split (they are calibrated on, and disclosed against, the primary result).

Reads data/processed/clustering_assignments.csv (every configuration of the clustering step) and re-runs
src.association.cluster_contrast unchanged on the chosen configuration, writing to results/metrics/cluster_robustness/<config_id>/.
Run after src.association.cluster_contrast:  python -m src.association.cluster_robustness
"""

from pathlib import Path
import argparse
import json
import platform

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

from . import cluster_contrast as cc
from .cluster_report import md_table
from .experiments import SURFACE, INK, style
from .segments import SEGMENTS_PATH, RFM_PATH, load_segments, name_segments

ASSIGNMENTS = Path("data/processed/clustering_assignments.csv")
PRIMARY_ID = (
    "log1p_standardized_kmeans_k2"  # the split Kiên selected; must reproduce customer_segments.csv
)
DEFAULT_ALTERNATIVES = ("log1p_standardized_agglomerative_k2",)
OUT = Path("results/metrics/cluster_robustness")
FIG = Path("results/figures/cluster_robustness")
REPORT = Path("reports/cluster_robustness_results.md")

# Pass criteria (fixed before running the alternatives).
MAX_RULE_SHARE = 0.05  # (a) engaged/occasional-higher rules / testable rules, and no_clear_difference must be the majority
MAX_OR_RATIO = 0.5  # (b) median stratified OR / median crude OR of itemsets
MAX_EXPOSURE_RATIO = 0.5  # (c) engaged-higher itemsets after exposure adjustment / before
BLUE, ORANGE, GREY = "#2a78d6", "#eb6834", "#8c8b86"


def extract_assignment(config_id, assignments_path=ASSIGNMENTS, out_dir=OUT):
    """Write CustomerID,cluster of one clustering configuration in the hand-off format `load_segments` accepts."""
    table = pd.read_csv(assignments_path, dtype={"CustomerID": "string"})
    part = table[table.config_id == config_id]
    if part.empty:
        raise ValueError(
            f"Unknown config_id {config_id!r}; available: {sorted(table.config_id.unique())[:5]}..."
        )
    part = part[["CustomerID", "cluster"]].reset_index(drop=True)
    path = Path(out_dir) / config_id / "segments.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    part.to_csv(path, index=False)
    return path


def named_labels(segments, rfm):
    """Series CustomerID -> 'engaged'/'occasional', named from the RFM profile (not from the arbitrary label)."""
    names = name_segments(segments, rfm)
    return pd.Series(
        segments.cluster.map(names).values, index=segments.CustomerID.astype(str)
    ), names


def agreement(primary, other):
    """Agreement of two named partitions over the same customers (labels already mapped to names)."""
    if set(primary.index) != set(other.index):
        raise ValueError("Partitions cover different customers")
    other = other.reindex(primary.index)
    return {
        "customers": int(len(primary)),
        "ari": float(adjusted_rand_score(primary, other)),
        "agreement": float((primary == other).mean()),
        "moved_engaged_to_occasional": int(
            ((primary == "engaged") & (other == "occasional")).sum()
        ),
        "moved_occasional_to_engaged": int(
            ((primary == "occasional") & (other == "engaged")).sum()
        ),
    }


def criteria(summary, items):
    """Three pass criteria on a contrast result (summary json + itemset table)."""
    rc, ic, icx = (
        summary["rule_classes"],
        summary["itemset_classes"],
        summary["itemset_classes_exposure_adjusted"],
    )
    testable = sum(rc.values()) - rc["insufficient"]
    higher = rc["engaged_higher"] + rc["occasional_higher"]
    rule_share = higher / testable if testable else float("nan")
    no_clear_share = rc["no_clear_difference"] / testable if testable else float("nan")
    or_ratio = float(items.or_mh.median() / items.crude_or.median())
    exposure_ratio = (
        icx["engaged_higher"] / ic["engaged_higher"] if ic["engaged_higher"] else float("nan")
    )
    row = {
        "rules_testable": int(testable),
        "rules_higher": int(higher),
        "rule_higher_share": rule_share,
        "rule_no_clear_share": no_clear_share,
        "itemset_crude_or_median": float(items.crude_or.median()),
        "itemset_or_mh_median": float(items.or_mh.median()),
        "or_ratio": or_ratio,
        "itemsets_engaged_higher": ic["engaged_higher"],
        "itemsets_engaged_higher_exposure": icx["engaged_higher"],
        "exposure_ratio": exposure_ratio,
    }
    row["pass_a"] = bool(rule_share < MAX_RULE_SHARE and no_clear_share > 0.5)
    row["pass_b"] = bool(or_ratio < MAX_OR_RATIO)
    row["pass_c"] = bool(exposure_ratio <= MAX_EXPOSURE_RATIO)
    row["robust"] = bool(row["pass_a"] and row["pass_b"] and row["pass_c"])
    return row


def analyse_config(
    config_id, input_path=cc.CLEANED_PATH, rfm_path=RFM_PATH, assignments=ASSIGNMENTS, out=OUT
):
    seg_path = extract_assignment(config_id, assignments, out)
    cdir = Path(out) / config_id
    summary = cc.run(input_path, seg_path, rfm_path, out=cdir, compare_old=False)
    items = pd.read_csv(cdir / "itemset_contrast.csv")
    row = criteria(summary, items)
    row.update(
        config_id=config_id,
        customers_engaged=summary["customers"]["engaged"],
        customers_occasional=summary["customers"]["occasional"],
        strata=summary["parameters"]["strata"],
        balance_gap=summary["parameters"]["balance_gap"],
    )
    return row


def run(
    config_ids=DEFAULT_ALTERNATIVES,
    input_path=cc.CLEANED_PATH,
    segments_path=SEGMENTS_PATH,
    rfm_path=RFM_PATH,
    assignments=ASSIGNMENTS,
    out=OUT,
    report=REPORT,
):
    out = Path(out)
    rfm = pd.read_csv(rfm_path, dtype={"CustomerID": "string"})
    main_seg = load_segments(segments_path)
    main_named, _ = named_labels(main_seg, rfm)
    # Control: the primary configuration re-run through this path must equal the shipped hand-off file.
    control = extract_assignment(PRIMARY_ID, assignments, out)
    if (
        not pd.read_csv(control, dtype={"CustomerID": "string"})
        .sort_values("CustomerID")
        .reset_index(drop=True)
        .equals(
            main_seg.sort_values("CustomerID").reset_index(drop=True).astype({"cluster": "int64"})
        )
    ):
        raise ValueError(
            f"{PRIMARY_ID} in {assignments} differs from {segments_path}; regenerate the clustering outputs"
        )
    rows, agree = [], []
    for cid in (PRIMARY_ID, *config_ids):
        print(f"== {cid}", flush=True)
        rows.append(analyse_config(cid, input_path, rfm_path, assignments, out))
        alt_named, _ = named_labels(load_segments(out / cid / "segments.csv"), rfm)
        agree.append({"config_id": cid, **agreement(main_named, alt_named)})
    table, agree = pd.DataFrame(rows), pd.DataFrame(agree)
    table.to_csv(out / "criteria.csv", index=False)
    agree.to_csv(out / "agreement.csv", index=False)
    summary = {
        "criteria": {
            "max_rule_share": MAX_RULE_SHARE,
            "max_or_ratio": MAX_OR_RATIO,
            "max_exposure_ratio": MAX_EXPOSURE_RATIO,
        },
        "primary": PRIMARY_ID,
        "alternatives": list(config_ids),
        "robust": {r.config_id: bool(r.robust) for r in table.itertuples()},
        "versions": dict(
            python=platform.python_version(), pandas=pd.__version__, numpy=np.__version__
        ),
    }
    (out / "cluster_robustness_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    figure(table)
    write_report(table, agree, summary, report)
    print(
        table[
            [
                "config_id",
                "rule_higher_share",
                "or_ratio",
                "exposure_ratio",
                "pass_a",
                "pass_b",
                "pass_c",
                "robust",
            ]
        ].to_string(index=False)
    )
    return table, agree, summary


def figure(table):
    FIG.mkdir(parents=True, exist_ok=True)
    panels = [
        ("rule_higher_share", "Luật khác biệt rõ / luật đủ bằng chứng", MAX_RULE_SHARE, "{:.1%}"),
        ("or_ratio", "Odds ratio trung vị: sau phân tầng / thô", MAX_OR_RATIO, "{:.2f}"),
        (
            "exposure_ratio",
            "Itemset engaged cao hơn: sau / trước hiệu chỉnh cơ hội mua",
            MAX_EXPOSURE_RATIO,
            "{:.2f}",
        ),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
    labels = [c.replace("log1p_standardized_", "").replace("_", " ") for c in table.config_id]
    colors = [BLUE] + [ORANGE] * (len(table) - 1)
    for ax, (col, title, limit, fmt) in zip(axes, panels):
        vals = table[col].astype(float).values
        bars = ax.bar(labels, vals, color=colors, edgecolor=SURFACE)
        ax.axhline(limit, color=GREY, linestyle="--", linewidth=1)
        ax.text(
            len(vals) - 0.5,
            limit,
            f"ngưỡng {limit:g}",
            va="bottom",
            ha="right",
            color=INK,
            fontsize=8,
        )
        for b, v in zip(bars, vals):
            ax.text(
                b.get_x() + b.get_width() / 2,
                v,
                fmt.format(v),
                ha="center",
                va="bottom",
                color=INK,
                fontsize=9,
            )
        ax.set_ylim(0, max(vals.max(), limit) * 1.25)
        style(ax, title, "", "")
        ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    path = FIG / "robustness_criteria.png"
    fig.savefig(path, dpi=300, facecolor=SURFACE)
    plt.close(fig)
    return path


def write_report(table, agree, summary, path=REPORT):
    alts = table[table.config_id != PRIMARY_ID]
    prim = table[table.config_id == PRIMARY_ID].iloc[0]
    verdict = {r.config_id: r.robust for r in table.itertuples()}
    view = pd.DataFrame(
        {
            "Cách chia": table.config_id,
            "Engaged": table.customers_engaged,
            "Occasional": table.customers_occasional,
            "Số tầng": table.strata,
            "(a) Luật khác biệt rõ": [
                f"{r.rules_higher}/{r.rules_testable} ({r.rule_higher_share:.1%})"
                for r in table.itertuples()
            ],
            "(b) OR trung vị sau/thô": [
                f"{r.itemset_or_mh_median:.2f}/{r.itemset_crude_or_median:.2f} = {r.or_ratio:.2f}"
                for r in table.itertuples()
            ],
            "(c) Itemset engaged cao hơn": [
                f"{r.itemsets_engaged_higher_exposure}/{r.itemsets_engaged_higher} = {r.exposure_ratio:.2f}"
                for r in table.itertuples()
            ],
            "Đạt a/b/c": [
                ("✓" if r.pass_a else "✗")
                + "/"
                + ("✓" if r.pass_b else "✗")
                + "/"
                + ("✓" if r.pass_c else "✗")
                for r in table.itertuples()
            ],
        }
    )
    agree_view = pd.DataFrame(
        {
            "Cách chia": agree.config_id,
            "Số khách": agree.customers,
            "Trùng khớp": agree.agreement.map("{:.2%}".format),
            "ARI": agree.ari.map("{:.3f}".format),
            "engaged → occasional": agree.moved_engaged_to_occasional,
            "occasional → engaged": agree.moved_occasional_to_engaged,
        }
    )
    lines = []
    for r in alts.itertuples():
        failed = [
            n for n, ok in (("(a)", r.pass_a), ("(b)", r.pass_b), ("(c)", r.pass_c)) if not ok
        ]
        lines.append(
            f"- `{r.config_id}`: "
            + (
                "đạt cả ba tiêu chí, nên kết luận chính **bền** với cách chia này."
                if r.robust
                else f"không đạt {', '.join(failed)}, nên kết luận chính **nhạy** với cách chia này (xem bảng)."
            )
        )
    bad = alts[~alts.robust.astype(bool)]
    if bad.empty:
        interpretation = (
            "Ở mọi cách chia thay thế, ba tiêu chí đều đạt, nên kết luận của `reports/cluster_contrast_results.md` "
            "(chưa thấy bằng chứng hai cụm khác nhau về xu hướng mua kèm) không phụ thuộc vào việc chọn K-Means hay cách chia thay thế."
        )
    else:
        a = agree.set_index("config_id")
        moved = "; ".join(
            f"`{c}`: {int(a.loc[c, 'moved_engaged_to_occasional'])} khách chuyển engaged → occasional, {int(a.loc[c, 'moved_occasional_to_engaged'])} khách chuyển ngược lại"
            for c in bad.config_id
        )
        interpretation = (
            f"Kết luận ở `reports/cluster_contrast_results.md` **không bền** với {len(bad)}/{len(alts)} cách chia thay thế. Đo được: {moved}. "
            "Khi nhóm `engaged` bị thu hẹp thành nhóm cực đoan hơn, số luật khác biệt rõ và số itemset còn “engaged cao hơn” sau hiệu chỉnh cơ hội mua đều tăng mạnh (bảng mục 4). "
            "Vì vậy câu “chưa có bằng chứng về khác biệt xu hướng mua kèm” chỉ đúng cho cách chia chính, và **không được phát biểu như một kết luận chung về hai nhóm khách hàng**. "
            "Một giả thuyết **chưa kiểm tra**: nhóm cực đoan hơn mua nhiều hóa đơn hơn, và phân tầng chỉ theo số mã khác nhau chưa kiểm soát hết tần suất mua; "
            "cần kiểm tra thêm (ví dụ phân tầng theo số hóa đơn) trước khi kết luận."
        )
    text = f"""# Độ bền của kết luận với cách chia cụm khác

Báo cáo này được tạo tự động bởi `python -m src.association.cluster_robustness`; mọi số lấy từ `results/metrics/cluster_robustness/`.

## 1. Mục đích và nguyên tắc
Cách chia chính vẫn là K-Means k=2 trên log1p(RFM) của phần Clustering (`{summary["primary"]}`). Các cách chia khác **không phải ứng viên để chọn**; chúng chỉ cho biết kết luận ở
`reports/cluster_contrast_results.md` có còn đúng khi chia khác đi hay không. Mã phân tích (`src/association/cluster_contrast.py`) được chạy lại **nguyên vẹn**, chỉ đổi file nhãn cụm.
Cụm vẫn được đặt tên theo hồ sơ RFM (không theo số nhãn), và phân tích dừng với lỗi nếu hồ sơ mơ hồ.

## 2. Tiêu chí bền (đặt trước khi chạy cách chia thay thế)
Kết luận được coi là bền nếu cả ba điều sau đều đúng:
- **(a)** luật khác biệt rõ (`engaged_higher` hoặc `occasional_higher`) chiếm dưới {MAX_RULE_SHARE:.0%} số luật đủ bằng chứng, và “không khác biệt rõ” là đa số;
- **(b)** trung vị odds ratio của itemset sau phân tầng chỉ còn dưới {MAX_OR_RATIO:.0%} so với trung vị thô;
- **(c)** số itemset `engaged_higher` sau hiệu chỉnh cơ hội mua không quá {MAX_EXPOSURE_RATIO:.0%} so với trước.

Các ngưỡng này được viết trước khi chạy cách chia thay thế, nhưng được chọn **sau khi đã biết kết quả của cách chia chính** ({prim.rule_higher_share:.1%} luật; tỷ số {prim.or_ratio:.2f}; tỷ số {prim.exposure_ratio:.2f}), nên chúng là mức bảo thủ chứ không phải tiêu chí độc lập.
Nếu tiêu chí không thỏa, kết luận ghi là nhạy với cách chia; cách chọn chính không đổi.

## 3. Mức đồng thuận với cách chia chính
Dòng `{PRIMARY_ID}` là phép kiểm tra đối chứng: chạy lại qua đường dẫn của báo cáo này phải trùng 100% với `customer_segments.csv`.

{md_table(agree_view)}

## 4. Kết quả

{md_table(view)}

![Tiêu chí bền](../results/figures/cluster_robustness/robustness_criteria.png)

{chr(10).join(lines)}

## 5. Diễn giải
{interpretation}

## 6. Hạn chế
- Chỉ thử các cách chia hai cụm đã có trong `clustering_assignments.csv`; chưa thử k lớn hơn (cần mã mới cho k cụm).
- Hai cách chia đều dựa trên cùng đặc trưng log1p(RFM), nên không độc lập hoàn toàn.
- Các ngưỡng tiêu chí là lựa chọn phân tích; không có cơ sở lý thuyết cho giá trị cụ thể.
- Mọi hạn chế của `reports/cluster_contrast_results.md` vẫn áp dụng (tương quan, không nhân quả; giỏ theo khách; hiệu chỉnh cơ hội mua liên quan Recency).

## 7. Tái lập
```powershell
python -m src.association.cluster_contrast
python -m src.association.cluster_robustness
```
Môi trường: Python {summary["versions"]["python"]}, pandas {summary["versions"]["pandas"]}, numpy {summary["versions"]["numpy"]}.
"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--configs",
        nargs="*",
        default=list(DEFAULT_ALTERNATIVES),
        help="config_id values from clustering_assignments.csv",
    )
    a = p.parse_args()
    run(tuple(a.configs))
