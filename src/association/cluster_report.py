"""Figures and the auto-generated report for the cluster-wise association analysis.

Run after src.association.cluster_arm:  python -m src.association.cluster_report
Every number in the report is read from results/metrics/cluster_association/*.csv|json.
"""

from pathlib import Path
import argparse
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, NullLocator

from .cluster_arm import OUT
from .experiments import SURFACE, INK, MUTED, GRID, style

FIG = Path("results/figures/cluster_association")
REPORT = Path("reports/cluster_association_results.md")
BLUE, ORANGE, GREY = "#2a78d6", "#eb6834", "#8c8b86"
COLOR = {"engaged": BLUE, "occasional": ORANGE, "known_id": GREY, "all": GREY}
VN = {"engaged": "Mức mua cao hơn", "occasional": "Mức mua thấp hơn"}


def load(out=OUT):
    t = {
        n: pd.read_csv(out / f"{n}.csv")
        for n in [
            "group_summary",
            "segment_profile",
            "overlap",
            "random_baseline",
            "rule_comparison",
            "rules_relative",
            "rules_absolute",
        ]
    }
    t["summary"] = json.loads(
        (out / "cluster_association_summary.json").read_text(encoding="utf-8")
    )
    return t


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    path = FIG / f"{name}.png"
    fig.savefig(path, dpi=300, facecolor=SURFACE)
    plt.close(fig)
    return path


def fig_denominators(t):
    """Share of customers, invoices and purchase value per cluster (known-ID base): the denominators behind every support."""
    g = t["group_summary"].set_index("group")
    p = t["segment_profile"].set_index("segment")
    known = g.loc["known_id", "invoices"]
    measures = ["Khách hàng", "Hóa đơn (giỏ hàng)", "Giá trị mua (Monetary)"]
    vals = {
        s: [p.loc[s, "customer_share"], g.loc[s, "invoices"] / known, p.loc[s, "monetary_share"]]
        for s in ["engaged", "occasional"]
    }
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = np.arange(3)
    for i, s in enumerate(["engaged", "occasional"]):
        bars = ax.bar(
            x + (i - 0.5) * 0.38, np.array(vals[s]) * 100, width=0.36, color=COLOR[s], label=VN[s]
        )
        for b, v in zip(bars, vals[s]):
            ax.text(
                b.get_x() + b.get_width() / 2,
                b.get_height() + 1,
                f"{v:.1%}",
                ha="center",
                color=INK,
                fontsize=9,
            )
    ax.set_xticks(x, measures)
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 1.0))
    style(
        ax,
        f"Mẫu số của từng cụm (chỉ khách có ID: {int(known):,} hóa đơn, {int(g.loc['known_id', 'customers']):,} khách)",
        "",
        "Tỷ lệ (%)",
    )
    return save(fig, "cluster_denominators")


def fig_rule_sets(t):
    c = t["rule_comparison"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1, 1.25]})
    ax = axes[0]
    order = [
        ("engaged_only", "Chỉ engaged", BLUE),
        ("both", "Cả hai cụm", GREY),
        ("occasional_only", "Chỉ occasional", ORANGE),
    ]
    for i, (k, label, col) in enumerate(order):
        n = int((c.category == k).sum())
        ax.barh(i, n, color=col)
        ax.text(n + 8, i, str(n), va="center", color=INK)
    ax.set_yticks(range(3), [o[1] for o in order])
    ax.invert_yaxis()
    ax.set_xlim(0, ax.get_xlim()[1] * 1.1)
    style(ax, "Luật đạt ngưỡng (support 1% trong chính cụm)", "Số luật", "")
    ax.grid(axis="x", color=GRID)
    ax.grid(axis="y", visible=False)
    ax = axes[1]
    labels = {
        "infrequent": "Dưới ngưỡng support ở cụm kia",
        "frequent_but_rule_filtered": "Itemset đủ phổ biến, luật bị lọc",
        "absent": "Không xuất hiện ở cụm kia",
    }
    cols = {"infrequent": "#b8c4d3", "frequent_but_rule_filtered": "#5c7694", "absent": "#2b3a4d"}
    for row, (cat, other, title) in enumerate(
        [
            ("engaged_only", "occasional", "Luật chỉ engaged, đo ở occasional"),
            ("occasional_only", "engaged", "Luật chỉ occasional, đo ở engaged"),
        ]
    ):
        sub = c[c.category == cat][f"status_{other}"].value_counts()
        left = 0
        for st in ["infrequent", "frequent_but_rule_filtered", "absent"]:
            n = int(sub.get(st, 0))
            if n:
                ax.barh(
                    row,
                    n,
                    left=left,
                    color=cols[st],
                    edgecolor=SURFACE,
                    linewidth=2,
                    label=labels[st] if row == 0 else None,
                )
                left += n
        parts = [
            int(sub.get(st, 0)) for st in ["infrequent", "frequent_but_rule_filtered", "absent"]
        ]
        ax.text(
            left + 6,
            row,
            " + ".join(str(x) for x in parts) + f" = {left}",
            va="center",
            color=INK,
            fontsize=9,
        )
    ax.set_yticks([0, 1], ["Chỉ engaged\n(đo ở occasional)", "Chỉ occasional\n(đo ở engaged)"])
    ax.invert_yaxis()
    ax.set_xlim(0, 640)
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=cols[s])
        for s in ["infrequent", "frequent_but_rule_filtered", "absent"]
    ]
    ax.legend(
        handles,
        [labels[s] for s in ["infrequent", "frequent_but_rule_filtered", "absent"]],
        frameon=False,
        loc="lower right",
        fontsize=8,
    )
    style(
        ax,
        "“Chỉ ở một cụm” thường chỉ là dưới ngưỡng ở cụm kia",
        "Số luật (dưới ngưỡng + itemset phổ biến bị lọc + không xuất hiện)",
        "",
    )
    ax.grid(axis="x", color=GRID)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    return save(fig, "cluster_rule_sets")


def fig_support_lift(t):
    r = t["rules_relative"]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    for s in ["occasional", "engaged"]:
        d = r[r.group == s]
        ax.scatter(
            d.support * 100,
            d.lift,
            s=22,
            color=COLOR[s],
            alpha=0.55,
            edgecolor=SURFACE,
            linewidth=0.6,
            label=f"{VN[s]}: {len(d)} luật",
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks([1, 1.5, 2, 3, 4])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_yticks([5, 10, 20, 40, 80])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.legend(frameon=False)
    style(
        ax,
        "Support (trên giỏ của chính cụm) và lift của các luật đạt ngưỡng",
        "Support (%) - log",
        "Lift - log",
    )
    ax.grid(axis="x", color=GRID, linewidth=0.5)
    return save(fig, "cluster_support_lift")


def fig_shared(t):
    c = t["rule_comparison"]
    b = c[c.category == "both"].copy()
    sig = b.delta_confidence_excludes_0.astype(bool)
    fig, ax = plt.subplots(figsize=(6.4, 6))
    lo, hi = 0.45, 1.02
    ax.plot([lo, hi], [lo, hi], color=GRID, linewidth=1)
    ax.errorbar(
        b.confidence_occasional,
        b.confidence_engaged,
        xerr=[
            b.confidence_occasional - b.confidence_occasional_lo,
            b.confidence_occasional_hi - b.confidence_occasional,
        ],
        yerr=[
            b.confidence_engaged - b.confidence_engaged_lo,
            b.confidence_engaged_hi - b.confidence_engaged,
        ],
        fmt="none",
        ecolor="#c3c2ba",
        elinewidth=0.8,
        zorder=1,
    )
    ax.scatter(
        b.confidence_occasional[~sig],
        b.confidence_engaged[~sig],
        s=26,
        color=GREY,
        edgecolor=SURFACE,
        linewidth=0.6,
        zorder=2,
        label=f"Khác biệt không vượt nhiễu mẫu ({int((~sig).sum())})",
    )
    ax.scatter(
        b.confidence_occasional[sig],
        b.confidence_engaged[sig],
        s=34,
        color=BLUE,
        edgecolor=SURFACE,
        linewidth=0.8,
        zorder=3,
        label=f"Khoảng tin cậy 95% của chênh lệch loại trừ 0 ({int(sig.sum())})",
    )
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal")
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    style(
        ax,
        f"Confidence của {len(b)} luật có ở cả hai cụm\n(thanh: khoảng 95%, bootstrap theo khách)",
        "Confidence ở occasional",
        "Confidence ở engaged",
    )
    ax.grid(axis="x", color=GRID, linewidth=0.5)
    return save(fig, "cluster_shared_rules")


def fig_jaccard(t):
    o, rb = t["overlap"], t["random_baseline"]
    o = o[o["mode"] == "relative"]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for row, (kind, label, col) in enumerate(
        [
            ("rules", "Tập luật", "rule_jaccard"),
            ("itemsets", "Tập itemset thường xuyên", "itemset_jaccard"),
        ]
    ):
        real = float(
            o[(o.left == "engaged") & (o.right == "occasional") & (o.kind == kind)].jaccard.iloc[0]
        )
        ax.scatter(
            rb[col],
            [row] * len(rb),
            s=40,
            color=GREY,
            label=f"Chia ngẫu nhiên theo khách, cùng cỡ ({len(rb)} lần)" if row == 0 else None,
            zorder=2,
        )
        ax.scatter(
            [real],
            [row],
            s=90,
            color=BLUE,
            marker="D",
            label="engaged vs occasional" if row == 0 else None,
            zorder=3,
        )
        ax.text(real, row + 0.16, f"{real:.2f}", ha="center", va="top", color=INK, fontsize=9)
    ax.set_yticks([0, 1], ["Tập luật", "Tập itemset thường xuyên"])
    ax.set_ylim(1.7, -0.6)
    ax.set_xlim(0, 1)
    ax.legend(frameon=False, loc="upper right", fontsize=8)
    style(
        ax,
        "Độ giống nhau (Jaccard) của hai nhóm: cụm thật so với mốc ngẫu nhiên",
        "Jaccard (1 = giống hệt)",
        "",
    )
    ax.grid(axis="x", color=GRID)
    ax.grid(axis="y", visible=False)
    return save(fig, "cluster_jaccard_vs_random")


def md_table(frame, floatfmt=None):
    floatfmt = floatfmt or {}
    cols = list(frame.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    columns = {c: frame[c].tolist() for c in cols}
    for i in range(len(frame)):
        cells = []
        for c in cols:
            v = columns[c][i]
            if isinstance(v, (float, np.floating)):
                v = "n/a" if not np.isfinite(v) else floatfmt.get(c, "{:.3f}").format(v)
            cells.append(str(v).replace("|", "/"))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def cut(s, n=38):
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def top_rules(r, group, n=8):
    d = r[r.group == group].sort_values(["count", "lift"], ascending=False).head(n)
    return pd.DataFrame(
        {
            "Vế trái": d.antecedent_desc.map(cut),
            "Vế phải": d.consequent_desc.map(cut),
            "Hóa đơn": d["count"].astype(int),
            "Support": d.support.map("{:.2%}".format),
            "Confidence": d.confidence.map("{:.2f}".format),
            "Lift": d.lift.map("{:.1f}".format),
            "Số khách": d.customers.astype(int),
        }
    )


def specific_rules(c, cat, n=6):
    me, other = ("engaged", "occasional") if cat == "engaged_only" else ("occasional", "engaged")
    d = c[c.category == cat].sort_values(f"count_{me}", ascending=False).head(n)
    return pd.DataFrame(
        {
            "Vế trái": d.antecedent_desc.map(cut),
            "Vế phải": d.consequent_desc.map(cut),
            f"Support {me}": d[f"support_{me}"].map("{:.2%}".format),
            f"Lift {me}": d[f"lift_{me}"].map("{:.1f}".format),
            f"Hóa đơn {other}": d[f"count_{other}"].astype(int),
            f"Support {other}": d[f"support_{other}"].map("{:.2%}".format),
            f"Lift {other}": d[f"lift_{other}"].map("{:.1f}".format),
            f"Trạng thái ở {other}": d[f"status_{other}"],
        }
    )


def write_report(t, figures, path=REPORT):
    s, g = t["summary"], t["group_summary"].set_index("group")
    c, o, rb, r = t["rule_comparison"], t["overlap"], t["random_baseline"], t["rules_relative"]
    prof = t["segment_profile"]
    rel = o[o["mode"] == "relative"]

    def jac(a, b, kind="rules", frame=rel):
        return float(
            frame[(frame.left == a) & (frame.right == b) & (frame.kind == kind)].jaccard.iloc[0]
        )

    cats = c.category.value_counts()
    eo, oo = c[c.category == "engaged_only"], c[c.category == "occasional_only"]
    both = c[c.category == "both"]
    p = s["parameters"]
    rj, ij = jac("engaged", "occasional"), jac("engaged", "occasional", "itemsets")
    below_all = bool((rb.rule_jaccard > rj).all())
    items_below_all = bool((rb.itemset_jaccard > ij).all())
    sig_c, sig_l = (
        int(both.delta_confidence_excludes_0.sum()),
        int(both.delta_lift_excludes_0.sum()),
    )
    absr = t["rules_absolute"]
    abs_counts = (
        absr.groupby("group")
        .size()
        .reindex(["all", "known_id", "engaged", "occasional"])
        .fillna(0)
        .astype(int)
    )
    prof_t = prof[
        [
            "segment",
            "original_cluster",
            "customers",
            "customer_share",
            "Recency_median",
            "Frequency_median",
            "Monetary_median",
            "monetary_share",
        ]
    ].copy()
    gs = g.reset_index()[
        [
            "group",
            "invoices",
            "customers",
            "invoices_without_id",
            "basket_size_mean",
            "basket_size_median",
            "min_count_relative",
            "itemsets_relative",
            "rules_relative",
            "relative_support_of_absolute_floor",
            "itemsets_absolute",
            "rules_absolute",
        ]
    ].copy()
    gs["relative_support_of_absolute_floor"] = gs.relative_support_of_absolute_floor.map(
        "{:.2%}".format
    )
    ov = rel[["left", "right", "kind", "left_size", "right_size", "shared", "jaccard"]]
    rbt = rb[
        [
            "seed",
            "small_invoices",
            "large_invoices",
            "small_rules",
            "large_rules",
            "shared_rules",
            "rule_jaccard",
            "itemset_jaccard",
        ]
    ]
    sup_occ = r[r.group == "occasional"]
    sup_eng = r[r.group == "engaged"]
    infreq = int((eo.status_occasional == "infrequent").sum())
    filt_conf = pd.concat(
        [
            eo[eo.status_occasional == "frequent_but_rule_filtered"].confidence_occasional,
            oo[oo.status_engaged == "frequent_but_rule_filtered"].confidence_engaged,
        ]
    ).dropna()
    shared_known = int(
        rel[
            (rel.left == "engaged") & (rel.right == "known_id") & (rel.kind == "rules")
        ].shared.iloc[0]
    )
    known_rules = int(
        rel[
            (rel.left == "engaged") & (rel.right == "known_id") & (rel.kind == "rules")
        ].right_size.iloc[0]
    )
    rbt = rbt.astype(
        {
            col: int
            for col in [
                "seed",
                "small_invoices",
                "large_invoices",
                "small_rules",
                "large_rules",
                "shared_rules",
            ]
        }
    )

    text = f"""# Clustering + Association Rule Mining: luật kết hợp theo cụm khách hàng

*Tài liệu này được sinh tự động bởi `src/association/cluster_report.py` từ các file trong `results/metrics/cluster_association/`. Mọi số liệu là kết quả đo thực tế của lần chạy đã ghi; không có số nhập tay.*

## 1. Dữ liệu, tham số và cách ghép

- Giao dịch: `data/processed/cleaned_transactions.csv` (giỏ = `InvoiceNo`, item = `StockCode`, mỗi mã một lần trong giỏ, bỏ qua `Quantity`).
- Cụm khách hàng: `customer_segments.csv` của Kiên Nguyễn (K-Means k=2 trên log1p(RFM), seed 42). Ghép **many-to-one theo `CustomerID`** (đọc dạng string), không theo thứ tự dòng.
  Hóa đơn không có `CustomerID` ({int(g.loc["all", "invoices_without_id"]):,} hóa đơn) không có nhãn cụm và **không được gán vào cụm nào**; chúng chỉ nằm trong nhóm `all`.
- Tên cụm được đặt theo hồ sơ RFM (cụm có median Recency thấp nhất và Frequency cao nhất là `engaged`), không theo số nhãn 0/1 vì nhãn có thể hoán đổi khi huấn luyện lại.
- Thuật toán: Apriori (bitmap) đã kiểm chứng ở phần ARM; tham số tham chiếu `min_support` = {p["min_support"]:.0%}, `min_confidence` = {p["min_confidence"]}, lift ≥ {p["min_lift"]}, vế phải một item.

{md_table(prof_t, {"customer_share": "{:.2%}", "monetary_share": "{:.2%}", "Recency_median": "{:.0f}", "Frequency_median": "{:.0f}", "Monetary_median": "{:.1f}"})}

## 2. Mẫu số: số giỏ hàng của từng nhóm

![Mẫu số]({Path("..").as_posix()}/{figures["denominators"].as_posix()})

{md_table(gs, {"basket_size_mean": "{:.1f}", "basket_size_median": "{:.0f}"})}

- `engaged` có {int(g.loc["engaged", "invoices"]):,} hóa đơn, `occasional` có {int(g.loc["occasional", "invoices"]):,} hóa đơn: `occasional` chiếm {g.loc["occasional", "customers"] / g.loc["known_id", "customers"]:.0%} số khách nhưng chỉ {g.loc["occasional", "invoices"] / g.loc["known_id", "invoices"]:.0%} số hóa đơn có ID.
- Cùng `min_support` {p["min_support"]:.0%} nghĩa là ngưỡng **{int(g.loc["engaged", "min_count_relative"])} hóa đơn** ở `engaged` nhưng chỉ **{int(g.loc["occasional", "min_count_relative"])} hóa đơn** ở `occasional`. Vì vậy support của hai cụm chỉ so sánh được khi nêu mẫu số (cột `n_baskets_*` trong `rule_comparison.csv`).
- Chế độ ngưỡng tuyệt đối ({int(g.loc["known_id", "min_count_relative"])} hóa đơn cho mọi nhóm, bằng ngưỡng của nhóm có ID): số luật = {", ".join(f"{k} {v}" for k, v in abs_counts.items())}. Tức ở ngưỡng bằng chứng tuyệt đối này `occasional` không còn luật nào (chỉ {int(g.loc["occasional", "itemsets_absolute"])} itemset), và ngưỡng tương đương {g.loc["occasional", "relative_support_of_absolute_floor"]:.1%} support trong cụm đó.

## 3. Luật theo từng cụm

- `engaged`: {int(g.loc["engaged", "itemsets_relative"]):,} itemset thường xuyên, **{int(g.loc["engaged", "rules_relative"])} luật**.
- `occasional`: {int(g.loc["occasional", "itemsets_relative"]):,} itemset thường xuyên, **{int(g.loc["occasional", "rules_relative"])} luật**.
- Số luật không tỉ lệ với số giỏ: một nhóm khách chọn **ngẫu nhiên** có cùng cỡ với `occasional` (~{int(rb.small_invoices.mean()):,} hóa đơn) cho {int(rb.small_rules.min())} đến {int(rb.small_rules.max())} luật trong {len(rb)} lần thử, nhiều hơn {int(g.loc["occasional", "rules_relative"])} luật của `occasional`.
  Số luật ở ngưỡng cố định rất nhạy với thành phần khách trong mẫu (xem mục 6), nên **không nên đọc số luật tuyệt đối như một đặc điểm ổn định của cụm**.

![Support và lift]({Path("..").as_posix()}/{figures["support_lift"].as_posix()})

### Các luật phổ biến nhất (theo số hóa đơn, không theo lift)

**engaged**

{md_table(top_rules(r, "engaged"))}

**occasional**

{md_table(top_rules(r, "occasional"))}

Lift cao không đủ để kết luận luật hữu ích khi support thấp: luật có count thấp thường có lift dao động mạnh. Cột `Số khách` cho biết số khách phân biệt đứng sau luật (trong cụm có {int(sup_eng.group_customers.iloc[0]):,} khách `engaged`, {int(sup_occ.group_customers.iloc[0]):,} khách `occasional`).
Số khách tối thiểu đứng sau một luật: `engaged` {int(sup_eng.customers.min())}, `occasional` {int(sup_occ.customers.min())}; số hóa đơn trên mỗi khách đứng sau luật có trung vị {sup_eng.invoices_per_customer.median():.2f} (`engaged`) và {sup_occ.invoices_per_customer.median():.2f} (`occasional`).

## 4. So sánh giữa các cụm

![Tập luật]({Path("..").as_posix()}/{figures["rule_sets"].as_posix()})

- Hợp của hai cụm: **{len(c)} luật**; chỉ `engaged` {int(cats.get("engaged_only", 0))}, chỉ `occasional` {int(cats.get("occasional_only", 0))}, **cả hai {int(cats.get("both", 0))}**. Jaccard tập luật = **{rj:.3f}**, Jaccard tập itemset = **{ij:.3f}**.
- **“Chỉ ở một cụm” chủ yếu là “dưới ngưỡng ở cụm kia”, không phải “không tồn tại”.** Trong {len(eo)} luật chỉ có ở `engaged`, {infreq} luật ({infreq / len(eo):.0%}) có số hóa đơn ở `occasional` thấp hơn ngưỡng {int(g.loc["occasional", "min_count_relative"])};
  số luật có itemset đủ phổ biến nhưng bị lọc theo confidence hoặc lift là {int((eo.status_occasional == "frequent_but_rule_filtered").sum())}; số luật hoàn toàn không xuất hiện: {int((eo.status_occasional == "absent").sum())}.
  Với {len(oo)} luật chỉ có ở `occasional`: {int((oo.status_engaged == "infrequent").sum())} dưới ngưỡng, {int((oo.status_engaged == "frequent_but_rule_filtered").sum())} itemset phổ biến nhưng bị lọc, {int((oo.status_engaged == "absent").sum())} không xuất hiện ở `engaged`.
  Vì cỡ mẫu `occasional` nhỏ hơn nhiều, các luật “đặc trưng cho engaged” có thể một phần chỉ phản ánh khả năng phát hiện, không chỉ là khác biệt hành vi.
- Với các luật “đủ phổ biến nhưng bị lọc”, confidence ở cụm kia nằm sát ngưỡng {p["min_confidence"]}: trung vị {filt_conf.median():.2f}, {(filt_conf >= p["min_confidence"] - 0.1).mean():.0%} trong khoảng [{p["min_confidence"] - 0.1:.1f}; {p["min_confidence"]}) ({len(filt_conf)} luật gồm cả hai chiều); nhiều luật “đặc trưng” như vậy chỉ là chênh lệch nhỏ quanh một ngưỡng cắt cố định.

**Luật chỉ có ở engaged (nhiều hóa đơn nhất)**

{md_table(specific_rules(c, "engaged_only"))}

**Luật chỉ có ở occasional (nhiều hóa đơn nhất)**

{md_table(specific_rules(c, "occasional_only"))}

### Luật có ở cả hai cụm

![Luật chung]({Path("..").as_posix()}/{figures["shared"].as_posix()})

- Trung vị chênh lệch confidence (engaged − occasional) trên {len(both)} luật chung: {both.delta_confidence.median():+.3f}; trung vị chênh lệch lift: {both.delta_lift.median():+.2f}.
- Khoảng tin cậy 95% bootstrap theo khách (tái chọn cả khách, {int(c.bootstrap_reps.iloc[0])} lần) của chênh lệch **loại trừ 0** ở {sig_c}/{len(both)} luật với confidence và {sig_l}/{len(both)} luật với lift.
  Phần lớn luật chung do đó có confidence **không khác biệt rõ ràng** giữa hai cụm sau khi tính nhiễu mẫu.

## 5. So sánh với luật toàn cục

Chênh lệch giữa luật cụm và luật toàn cục gồm **hai nguồn**: (i) bỏ hóa đơn không ID, (ii) tách theo cụm. Hai nguồn được tách bằng baseline `known_id` (cùng tập hóa đơn với hai cụm):

{md_table(ov, {"jaccard": "{:.3f}"})}

- `known_id` vs `all` (chỉ do bỏ hóa đơn không ID): Jaccard luật = {jac("known_id", "all"):.3f}, itemset = {jac("known_id", "all", "itemsets"):.3f}.
- `engaged` vs `known_id`: {jac("engaged", "known_id"):.3f}; `occasional` vs `known_id`: {jac("occasional", "known_id"):.3f}. `engaged` chiếm {g.loc["engaged", "invoices"] / g.loc["known_id", "invoices"]:.0%} số hóa đơn có ID, và {shared_known}/{known_rules} luật của `known_id` cũng là luật của `engaged`; luật toàn cục có ID vì vậy chủ yếu phản ánh `engaged`.
- So sánh trực tiếp luật cụm với luật `all` pha trộn cả hai nguồn; nên dùng `known_id` làm baseline công bằng.

## 6. Mốc ngẫu nhiên: cụm có tạo khác biệt vượt nhiễu không?

Mốc: chia cùng tập hóa đơn có ID thành hai nhóm khách **ngẫu nhiên** có số hóa đơn bằng hai cụm ({len(rb)} hạt giống, chia theo khách để giữ nguyên cấu trúc nhiều hóa đơn/khách).

![Jaccard]({Path("..").as_posix()}/{figures["jaccard"].as_posix()})

{md_table(rbt, {"rule_jaccard": "{:.3f}", "itemset_jaccard": "{:.3f}"})}

- Jaccard luật: cụm thật {rj:.3f}; ngẫu nhiên {rb.rule_jaccard.min():.3f} đến {rb.rule_jaccard.max():.3f} (trung bình {rb.rule_jaccard.mean():.3f}). Cụm thật {"thấp hơn mọi" if below_all else "không thấp hơn mọi"} lần chia ngẫu nhiên.
- Jaccard itemset: cụm thật {ij:.3f}; ngẫu nhiên {rb.itemset_jaccard.min():.3f} đến {rb.itemset_jaccard.max():.3f}. Cụm thật {"thấp hơn mọi" if items_below_all else "không thấp hơn mọi"} lần chia ngẫu nhiên.
- Mốc ngẫu nhiên cũng dao động mạnh (số luật mỗi nhóm {int(min(rb.small_rules.min(), rb.large_rules.min()))} đến {int(max(rb.small_rules.max(), rb.large_rules.max()))}), do ngưỡng 1% nằm sát nhiều itemset. Chỉ {len(rb)} hạt giống nên đây là mốc tham chiếu, không phải kiểm định thống kê.

## 7. Nhận xét

1. {"Tập luật của hai cụm giống nhau ít hơn mọi lần chia ngẫu nhiên cùng cỡ (mục 6), nên cách chia theo RFM có liên hệ với khác biệt về tổ hợp sản phẩm" if below_all else "Tập luật của hai cụm không giống nhau ít hơn mọi lần chia ngẫu nhiên cùng cỡ (mục 6), nên chưa đủ cơ sở nói cách chia theo RFM tạo ra khác biệt"}; bằng chứng chỉ là {len(rb)} lần chia ngẫu nhiên và một cấu hình ngưỡng.
2. Phần lớn “luật đặc trưng” là luật dưới ngưỡng ở cụm kia ({infreq}/{len(eo)} luật chỉ có ở `engaged`) hoặc sát ngưỡng confidence (mục 4), không phải tổ hợp biến mất. Chỉ nên gọi một luật là đặc trưng cho cụm khi cả confidence/lift lẫn count khác biệt vượt khoảng tin cậy.
3. Với {len(both)} luật có ở cả hai cụm, khoảng tin cậy của chênh lệch confidence loại trừ 0 ở {sig_c}/{len(both)} luật và của chênh lệch lift ở {sig_l}/{len(both)} luật (mục 4). Lift nhạy với tần suất của mặt hàng ở vế phải trong từng cụm, nên khác biệt lift cần đọc cùng count.
4. Đây là mô tả tương quan trong dữ liệu quan sát, không suy ra quan hệ nhân quả hay hiệu quả gợi ý sản phẩm.

## 8. Hạn chế

- Chỉ hai cụm, cụm thô; theo báo cáo clustering của Kiên Nguyễn, Silhouette khoảng 0,43 và ranh giới cụm không duy nhất (Agglomerative đồng thuận 87,29% khách).
- Nhãn cụm tính trên toàn kỳ quan sát nên không dùng được để dự đoán tương lai; phần này chỉ mô tả.
- {int(g.loc["all", "invoices_without_id"]):,} hóa đơn không ID bị loại khỏi phân tích theo cụm; đã đo ảnh hưởng ở mục 5.
- Một cấu hình tham chiếu (1%, 0,5, lift ≥ 1, vế phải một item); kết quả ở ngưỡng khác chưa được khảo sát theo cụm.
- Bootstrap theo khách chỉ phản ánh nhiễu lấy mẫu, không phản ánh ổn định theo thời gian; chưa kiểm tra ổn định theo thời gian cho luật theo cụm.
- Đánh giá khả năng gợi ý sản phẩm không thuộc phạm vi phần này (mục 8 AGENTS.md).
- So sánh ở mức hóa đơn bị ngưỡng chi phối; phân tích không phụ thuộc ngưỡng trên giỏ theo khách, có kiểm soát khối lượng mua và cơ hội mua, ở `reports/cluster_contrast_results.md`.

## 9. Tái lập

```powershell
python -m src.association.cluster_arm      # khai phá, so sánh, bootstrap, mốc ngẫu nhiên
python -m src.association.cluster_report   # biểu đồ và báo cáo này
python -m unittest discover -s tests -v
```

Tham số: `min_support` {p["min_support"]}, `min_confidence` {p["min_confidence"]}, `min_lift` {p["min_lift"]}, bootstrap {p["bootstrap_reps"]} lần (seed {p["bootstrap_seed"]}), {p["random_seeds"]} hạt giống chia ngẫu nhiên. Môi trường: Python {s["versions"]["python"]}, pandas {s["versions"]["pandas"]}, numpy {s["versions"]["numpy"]}.
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run(out=OUT, report=REPORT):
    t = load(out)
    figures = {
        "denominators": fig_denominators(t),
        "rule_sets": fig_rule_sets(t),
        "support_lift": fig_support_lift(t),
        "shared": fig_shared(t),
        "jaccard": fig_jaccard(t),
    }
    path = write_report(t, figures, report)
    print(f"Wrote {path} and {len(figures)} figures in {FIG}")
    return figures


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
