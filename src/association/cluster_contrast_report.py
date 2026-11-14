"""Figures and auto-generated report for the customer-level cluster contrast.

Run after src.association.cluster_contrast:  python -m src.association.cluster_contrast_report
Every number in the report is read from results/metrics/cluster_contrast/*.csv|json.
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

from .cluster_contrast import OUT, MIN_EFFECT, ALPHA, BALANCE_TOLERANCE
from .cluster_report import md_table, cut
from .experiments import SURFACE, INK, GRID, style

FIG = Path("results/figures/cluster_contrast")
REPORT = Path("reports/cluster_contrast_results.md")
BLUE, ORANGE, GREY, LIGHT = "#2a78d6", "#eb6834", "#8c8b86", "#cfcdc6"
CLASS_COLOR = {
    "engaged_higher": BLUE,
    "occasional_higher": ORANGE,
    "no_clear_difference": GREY,
    "insufficient": LIGHT,
}
OLD_VN = {
    "both": "Cả hai cụm",
    "engaged_only": "Chỉ engaged",
    "occasional_only": "Chỉ occasional",
    "not_in_invoice_level_union": "Không thuộc hợp luật ở mức hóa đơn",
}
CLASS_VN = {
    "engaged_higher": "engaged cao hơn",
    "occasional_higher": "occasional cao hơn",
    "no_clear_difference": "không khác biệt rõ",
    "insufficient": "không đủ bằng chứng",
}


def load(out=OUT):
    names = [
        "itemset_contrast",
        "rule_contrast",
        "itemset_contrast_exposure",
        "rule_contrast_exposure",
        "sensitivity",
        "strata_balance",
        "breadth_by_cluster",
        "breadth_strata",
    ]
    t = {n: pd.read_csv(out / f"{n}.csv") for n in names}
    cross = out / "old_vs_new_classification.csv"
    t["old_vs_new"] = pd.read_csv(cross) if cross.exists() else None
    t["summary"] = json.loads((out / "cluster_contrast_summary.json").read_text(encoding="utf-8"))
    return t


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    path = FIG / f"{name}.png"
    fig.savefig(path, dpi=300, facecolor=SURFACE)
    plt.close(fig)
    return path


def fig_breadth(t, cdb_breadth):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1.3, 1]})
    ax = axes[0]
    bins = np.logspace(
        0, np.log10(max(cdb_breadth["engaged"].max(), cdb_breadth["occasional"].max()) + 1), 32
    )
    for arm, color, label in [("occasional", ORANGE, "occasional"), ("engaged", BLUE, "engaged")]:
        ax.hist(
            cdb_breadth[arm],
            bins=bins,
            color=color,
            alpha=0.6,
            label=f"{label} (trung vị {np.median(cdb_breadth[arm]):.0f} mã)",
            edgecolor=SURFACE,
        )
    ax.set_xscale("log")
    ax.set_xticks([1, 3, 10, 30, 100, 300, 1000])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.legend(frameon=False)
    style(
        ax, "Số mã sản phẩm khác nhau mỗi khách", "Số StockCode khác nhau đã mua (log)", "Số khách"
    )
    ax = axes[1]
    b = t["strata_balance"]
    ax.plot(b.strata_requested, b.balance_gap, marker="o", color=BLUE)
    ax.axhline(BALANCE_TOLERANCE, color=GREY, linestyle="--", linewidth=1)
    ax.text(
        b.strata_requested.max(),
        BALANCE_TOLERANCE,
        f" dung sai {BALANCE_TOLERANCE}",
        va="bottom",
        ha="right",
        color=INK,
        fontsize=9,
    )
    chosen = int(t["summary"]["parameters"]["strata"])
    ax.scatter(
        [chosen],
        [float(b[b.strata_requested == chosen].balance_gap.iloc[0])],
        s=110,
        facecolor="none",
        edgecolor=ORANGE,
        linewidth=2,
        zorder=3,
    )
    ax.set_xscale("log")
    ax.set_xticks(b.strata_requested)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_locator(NullLocator())
    style(
        ax,
        f"Độ lệch số mã còn lại trong tầng (chọn {chosen} tầng)",
        "Số tầng (log)",
        "Độ lệch |ln(trung vị engaged / occasional)|",
    )
    return save(fig, "contrast_breadth")


def fig_ladder(t):
    sens = t["sensitivity"]
    primary = sens[
        (sens.support == t["summary"]["parameters"]["support"])
        & (sens.strata_requested == t["summary"]["parameters"]["strata"])
    ]
    plain, exposed = (
        primary[~primary.exposure_adjusted.astype(bool)].iloc[0],
        primary[primary.exposure_adjusted.astype(bool)].iloc[0],
    )
    rows = []
    for kind, tested in (("Itemset (độ dài 2 đến 3)", "itemsets"), ("Luật A ⇒ B", "rules")):
        n = plain[f"{tested}_tested"]
        rows.append(
            (
                kind,
                [
                    plain[f"{tested}_crude_or_ge_threshold"] / n,
                    plain[f"{tested}_engaged_higher"] / n,
                    exposed[f"{tested}_engaged_higher"] / n,
                ],
            )
        )
    steps = [
        "Thô: odds ratio ≥ 1,5\n(không kiểm định)",
        "Sau phân tầng theo\nsố mã (có kiểm định)",
        "Thêm hiệu chỉnh\ncơ hội mua",
    ]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    x = np.arange(len(rows))
    for i, (step, color) in enumerate(zip(steps, ["#b8c4d3", "#5c7694", BLUE])):
        vals = [r[1][i] * 100 for r in rows]
        bars = ax.bar(
            x + (i - 1) * 0.27,
            vals,
            width=0.25,
            color=color,
            label=step.replace("\n", " "),
            edgecolor=SURFACE,
        )
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + 1.5,
                f"{v:.1f}%",
                ha="center",
                color=INK,
                fontsize=9,
            )
    ax.set_xticks(x, [r[0] for r in rows])
    ax.set_ylim(0, 112)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    style(
        ax,
        "Tỷ lệ được xếp “engaged cao hơn” sau từng bước kiểm soát nhiễu",
        "",
        "Tỷ lệ trên số itemset / luật đã đo (%)",
    )
    return save(fig, "contrast_ladder")


def fig_volcano(t):
    r = t["rule_contrast"]
    r = r[r.classification != "insufficient"]
    fig, ax = plt.subplots(figsize=(8, 5.2))
    for cls in ("no_clear_difference", "occasional_higher", "engaged_higher"):
        d = r[r.classification == cls]
        ax.scatter(
            d.or_mh,
            -np.log10(np.clip(d.q, 1e-12, 1)),
            s=22,
            color=CLASS_COLOR[cls],
            alpha=0.75,
            edgecolor=SURFACE,
            linewidth=0.5,
            label=f"{CLASS_VN[cls]} ({len(d)})",
        )
    ax.set_xscale("log")
    ax.set_xticks([0.25, 0.5, 1, 2, 4, 8, 16])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_locator(NullLocator())
    for v in (1 / MIN_EFFECT, MIN_EFFECT):
        ax.axvline(v, color=GRID, linestyle="--")
    ax.axhline(-np.log10(ALPHA), color=GRID, linestyle="--")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    style(
        ax,
        f"Luật: odds ratio Mantel–Haenszel và q (BH); {int((t['rule_contrast'].classification == 'insufficient').sum())} luật không đủ bằng chứng không vẽ",
        "Odds ratio P(B | A): engaged so với occasional (log; > 1 là engaged cao hơn)",
        "q = −log10 (q-value BH)",
    )
    ax.grid(axis="x", color=GRID, linewidth=0.5)
    return save(fig, "contrast_volcano_rules")


def fmt_q(q):
    return "< 0.001" if q < 0.001 else f"{q:.3f}"


def top_rules(frame, n=8):
    d = frame[frame.classification == "engaged_higher"].sort_values("q").head(n)
    return pd.DataFrame(
        {
            "Vế trái": d.antecedent_desc.map(lambda s: cut(s, 42)),
            "Vế phải": d.consequent_desc.map(lambda s: cut(s, 36)),
            "P(B|A) engaged": d.confidence_engaged.map("{:.2f}".format),
            "P(B|A) occasional": d.confidence_occasional.map("{:.2f}".format),
            "OR thô": d.crude_or.map("{:.1f}".format),
            "OR hiệu chỉnh": d.or_mh.map("{:.1f}".format),
            "KTC 95%": [f"{a:.1f} đến {b:.1f}" for a, b in zip(d.ci_lo, d.ci_hi)],
            "q": d.q.map(fmt_q),
            "Khách có A (E / O)": [
                f"{int(a)} / {int(b)}" for a, b in zip(d.n_engaged, d.n_occasional)
            ],
        }
    )


def top_itemsets(frame, cls, n=6, sort="q"):
    d = frame[frame.classification == cls].sort_values(sort, ascending=(sort == "q")).head(n)
    return pd.DataFrame(
        {
            "Itemset": d.description.map(lambda s: cut(s, 70)),
            "Khách engaged": d.share_engaged.map("{:.1%}".format),
            "Khách occasional": d.share_occasional.map("{:.1%}".format),
            "OR thô": d.crude_or.map("{:.1f}".format),
            "OR hiệu chỉnh": d.or_mh.map("{:.2f}".format),
            "KTC 95%": [f"{a:.2f} đến {b:.2f}" for a, b in zip(d.ci_lo, d.ci_hi)],
            "q": d.q.map(fmt_q),
            "Chưa kịp mua (E / O)": [
                f"{a:.0%} / {b:.0%}" for a, b in zip(d.no_chance_engaged, d.no_chance_occasional)
            ],
        }
    )


def write_report(t, figures, path=REPORT):
    s, p = t["summary"], t["summary"]["parameters"]
    items, rules, items_x, rules_x = (
        t["itemset_contrast"],
        t["rule_contrast"],
        t["itemset_contrast_exposure"],
        t["rule_contrast_exposure"],
    )
    sens, bd = t["sensitivity"], t["breadth_by_cluster"].set_index("arm")
    n_i, n_r = len(items), len(rules)
    ic, rc, icx, rcx = (
        s["itemset_classes"],
        s["rule_classes"],
        s["itemset_classes_exposure_adjusted"],
        s["rule_classes_exposure_adjusted"],
    )
    testable = n_r - rc["insufficient"]
    crude_i, crude_r = (items.crude_or >= MIN_EFFECT).mean(), (rules.crude_or >= MIN_EFFECT).mean()
    eh = items[items.classification == "engaged_higher"]
    both_classes = pd.crosstab(items.classification, items_x.classification)
    still = (
        int(both_classes.loc["engaged_higher", "engaged_higher"])
        if "engaged_higher" in both_classes.columns
        else 0
    )
    balance = t["strata_balance"]
    gap_first, gap_chosen = float(balance.balance_gap.iloc[0]), p["balance_gap"]
    sens_view = sens[
        [
            "support",
            "strata_requested",
            "exposure_adjusted",
            "itemsets_tested",
            "itemsets_engaged_higher",
            "itemsets_occasional_higher",
            "rules_tested",
            "rules_engaged_higher",
            "rules_occasional_higher",
            "rules_insufficient",
        ]
    ].copy()
    sens_view["support"] = sens_view.support.map("{:.0%}".format)
    sens_view["exposure_adjusted"] = sens_view.exposure_adjusted.map({True: "có", False: "không"})
    old = t["old_vs_new"]
    share = sens.rules_engaged_higher / (sens.rules_tested - sens.rules_insufficient)
    old_text, old_note = "", ""
    if old is not None:
        old = old.assign(category=old.category.map(OLD_VN).fillna(old.category))
        old_text = md_table(
            old.rename(
                columns={
                    "category": "Phân loại ở mức hóa đơn (báo cáo trước)",
                    **{c: CLASS_VN[c] for c in CLASS_VN},
                }
            )
        )
        eo = old[old.category == OLD_VN["engaged_only"]].iloc[0]
        eo_total = int(eo[list(CLASS_VN)].sum())
        old_note = (
            f"Trong {eo_total} luật “chỉ có ở engaged” theo ngưỡng ở mức hóa đơn, chỉ {int(eo.engaged_higher)} luật còn khác biệt rõ khi đo trực tiếp ở cả hai cụm; "
            f"{int(eo.no_clear_difference)} luật không khác biệt rõ và {int(eo.insufficient)} luật không đủ bằng chứng (ít hơn {p['min_group']} khách có vế trái ở `occasional`), nên với nhóm cuối chưa thể kết luận."
        )
    strata = t["breadth_strata"]
    chosen_k = p["strata"]

    text = f"""# Clustering + ARM: so sánh hai cụm không phụ thuộc ngưỡng, trên giỏ theo khách

*Tài liệu được sinh tự động bởi `src/association/cluster_contrast_report.py` từ `results/metrics/cluster_contrast/`. Mọi số liệu là kết quả đo thực tế của lần chạy đã ghi.*

## 1. Vì sao cần phân tích này

Báo cáo trước (`cluster_association_results.md`) so sánh **tập luật vượt ngưỡng** của hai cụm. Kết quả bị ngưỡng chi phối: phần lớn luật “chỉ có ở một cụm” chỉ là dưới ngưỡng ở cụm kia.
Phân tích này bỏ ngưỡng: mỗi itemset và mỗi luật được **đo ở cả hai cụm** và so sánh bằng kiểm định, đồng thời kiểm soát hai nguồn gây nhiễu đã phát hiện được trong dữ liệu.

## 2. Thiết kế

- **Đơn vị: giỏ theo khách** (mỗi khách = tập mọi `StockCode` đã mua), {s["customers"]["engaged"]:,} khách `engaged` và {s["customers"]["occasional"]:,} khách `occasional`. Một khách thuộc đúng một cụm nên các khách độc lập với nhau và kiểm định 2×2 là hợp lệ.
  Đây **không phải** định nghĩa giao dịch của các phần trước (hóa đơn), nên kết quả không so trực tiếp được về support.
- **Tập đối tượng:** itemset độ dài 2 đến {p["max_len"]} phổ biến ở support khách ≥ {p["support"]:.0%} trên **toàn bộ khách có ID gộp chung** (không thiên về cụm nào), sau đó đo ở cả hai cụm. {n_i:,} itemset và {n_r:,} luật (confidence ≥ {p["min_confidence"]}, lift ≥ {p["min_lift"]}, vế phải một item).
- **Chỉ số cho itemset:** tỷ lệ khách trong từng cụm có itemset và odds ratio. **Cho luật A ⇒ B:** trong số khách đã mua A, tỷ lệ mua thêm B (P(B | A)) ở từng cụm và odds ratio giữa hai cụm.
- **Kiểm soát nhiễu 1, khối lượng mua:** khách `engaged` mua nhiều mã hơn hẳn (mục 3), nên mọi itemset sẽ “phổ biến hơn” ở họ. Khách được chia thành tầng theo số mã khác nhau và hai cụm chỉ so sánh trong cùng tầng (ước lượng Mantel–Haenszel, kiểm định Cochran–Mantel–Haenszel, khoảng tin cậy Robins–Breslow–Greenland).
- **Kiểm soát nhiễu 2, cơ hội mua:** `occasional` là nhóm đã lâu không mua, nên nhiều khách đã ngừng mua **trước khi** một mặt hàng ra mắt (mục 5). Phân tích hiệu chỉnh chỉ giữ những khách còn hoạt động từ ngày mặt hàng mới nhất trong itemset bắt đầu bán.
- **Phân loại:** `engaged cao hơn` / `occasional cao hơn` khi q (Benjamini–Hochberg, trên từng nhóm itemset hoặc luật) < {ALPHA}, khoảng tin cậy của odds ratio loại trừ 1 và odds ratio ≥ {MIN_EFFECT} (hoặc ≤ 1/{MIN_EFFECT}); `không đủ bằng chứng` khi một cụm có ít hơn {p["min_group"]} khách trong tập khách có A; còn lại là `không khác biệt rõ`.
  Ngưỡng odds ratio {MIN_EFFECT} và α = {ALPHA} là lựa chọn của người phân tích, đặt trong mã trước khi chạy lần đầu; dung sai cân bằng và hiệu chỉnh cơ hội mua thì không (xem mục 3).

## 3. Nhiễu do khối lượng mua và cách chọn số tầng

![Số mã và cân bằng](../{figures["breadth"].as_posix()})

Số mã khác nhau mỗi khách: `engaged` trung vị {bd.loc["engaged", "50%"]:.0f} (phân vị 10 đến 90: {bd.loc["engaged", "10%"]:.0f} đến {bd.loc["engaged", "90%"]:.0f}), `occasional` trung vị {bd.loc["occasional", "50%"]:.0f} ({bd.loc["occasional", "10%"]:.0f} đến {bd.loc["occasional", "90%"]:.0f}).
Hai cụm vẫn chồng lấn đủ để so trong cùng tầng.

Số tầng được chọn **theo độ cân bằng của số mã**, không theo số luật hay itemset được xếp khác biệt: số tầng nhỏ nhất trong {list(balance.strata_requested)} làm độ lệch trung vị còn lại trong tầng ≤ {BALANCE_TOLERANCE}. Với {int(balance.strata_requested.iloc[0])} tầng độ lệch còn {gap_first:.3f}; được chọn **{chosen_k} tầng** (độ lệch {gap_chosen:.3f}).
**Minh bạch về thứ tự thực hiện:** bản chạy đầu dùng 5 tầng; sau khi thấy ở tầng trên cùng `engaged` vẫn có trung vị số mã cao hơn hẳn, tiêu chí cân bằng này và dung sai {BALANCE_TOLERANCE} mới được đặt ra (dung sai là lựa chọn của người phân tích). Hiệu chỉnh cơ hội mua (mục 5) cũng được thêm sau khi thấy các itemset dòng PAISLEY PARK có chênh lệch lớn nhất. Hai bước này vì vậy không phải thiết kế định trước.
Chọn số tầng quá ít để lại nhiễu: ở 10 tầng số itemset được xếp “engaged cao hơn” là {int(sens[(sens.strata_requested == 10) & (sens.support == p["support"]) & (~sens.exposure_adjusted.astype(bool))].itemsets_engaged_higher.iloc[0]) if ((sens.strata_requested == 10) & (sens.support == p["support"]) & (~sens.exposure_adjusted.astype(bool))).any() else float("nan")}, so với {ic["engaged_higher"]} ở {chosen_k} tầng.

{md_table(balance, {"balance_gap": "{:.4f}"})}

## 4. Kết quả

![Các bước kiểm soát nhiễu]({Path("..").as_posix()}/{figures["ladder"].as_posix()})

| | Itemset ({n_i:,}) | Luật ({n_r:,}) |
|---|---:|---:|
| Odds ratio thô ≥ {MIN_EFFECT} (không kiểm định) | {int((items.crude_or >= MIN_EFFECT).sum())} ({crude_i:.1%}) | {int((rules.crude_or >= MIN_EFFECT).sum())} ({crude_r:.1%}) |
| `engaged` cao hơn, sau phân tầng theo số mã | {ic["engaged_higher"]} ({ic["engaged_higher"] / n_i:.1%}) | {rc["engaged_higher"]} ({rc["engaged_higher"] / n_r:.1%}) |
| `occasional` cao hơn, sau phân tầng theo số mã | {ic["occasional_higher"]} | {rc["occasional_higher"]} |
| không khác biệt rõ | {ic["no_clear_difference"]} | {rc["no_clear_difference"]} |
| không đủ bằng chứng | {ic["insufficient"]} | {rc["insufficient"]} |
| `engaged` cao hơn, thêm hiệu chỉnh cơ hội mua | {icx["engaged_higher"]} ({icx["engaged_higher"] / n_i:.1%}) | {rcx["engaged_higher"]} ({rcx["engaged_higher"] / n_r:.1%}) |
| `occasional` cao hơn, thêm hiệu chỉnh cơ hội mua | {icx["occasional_higher"]} | {rcx["occasional_higher"]} |

- Odds ratio thô trung vị: itemset {items.crude_or.median():.2f}, luật {rules.crude_or.median():.2f}; sau phân tầng: itemset {items.or_mh.median():.2f}, luật {rules.or_mh.median():.2f}. Phần lớn khác biệt thô giữa hai cụm biến mất hoặc co lại khi so các khách có cùng số mã.
- Với **luật**, trong {testable:,} luật đủ bằng chứng chỉ {rc["engaged_higher"]} luật ({rc["engaged_higher"] / testable:.1%}) có P(B | A) khác nhau rõ giữa hai cụm ở cùng mức số mã, và {rc["occasional_higher"]} luật theo chiều ngược lại. Nghĩa là khi một khách đã mua A, khả năng mua thêm B **nhìn chung giống nhau** giữa hai cụm.
- Với **itemset**, {ic["engaged_higher"]} itemset vẫn phổ biến hơn rõ ở `engaged` ở cùng mức số mã; sau khi hiệu chỉnh cơ hội mua còn {icx["engaged_higher"]} (tất cả {still} itemset này đã nằm trong nhóm trước hiệu chỉnh).
  Các itemset này vẫn chưa được giải thích; những khả năng chưa kiểm tra gồm số hóa đơn (tần suất mua) khác nhau ngoài số mã khác nhau, và việc tập itemset được lấy từ khách gộp chung nên nghiêng về mặt hàng phổ biến ở nhóm mua nhiều.
  Tập đối tượng như vậy có thể cũng làm itemset “occasional cao hơn” hiếm theo cách chọn, nên không nên đọc số 0 ở chiều đó như bằng chứng rằng `occasional` không có sở thích riêng.

![Luật]({Path("..").as_posix()}/{figures["volcano"].as_posix()})

### Luật có P(B | A) khác nhau rõ giữa hai cụm (sau phân tầng theo số mã)

{md_table(top_rules(rules)) if rc["engaged_higher"] else "*Không có luật nào.*"}

Khoảng tin cậy của các luật này rộng (cột `KTC 95%`) và dựa trên số khách có A của `occasional` còn nhỏ; coi đây là ứng viên để kiểm tra thêm, không phải kết luận.

### Itemset phổ biến hơn rõ ở engaged sau hiệu chỉnh số mã (sắp theo q, trước hiệu chỉnh cơ hội mua)

{md_table(top_itemsets(items, "engaged_higher", 6))}

### Itemset phổ biến hơn rõ ở occasional

{md_table(top_itemsets(items, "occasional_higher", 6)) if ic["occasional_higher"] else "*Không có itemset nào.*"}

## 5. Nhiễu do cơ hội mua

Với {n_i:,} itemset, tỷ lệ khách chưa có cơ hội mua (lần mua cuối trước ngày mặt hàng mới nhất của itemset bắt đầu bán) có trung vị {items.no_chance_engaged.median():.1%} ở `engaged` và {items.no_chance_occasional.median():.1%} ở `occasional`; ở các itemset được xếp “engaged cao hơn” trước hiệu chỉnh, trung bình là {eh.no_chance_engaged.mean():.1%} và {eh.no_chance_occasional.mean():.1%}.
Ngày bắt đầu bán lấy từ lần xuất hiện đầu tiên trong **toàn bộ** hóa đơn đã làm sạch, kể cả hóa đơn không có `CustomerID`, vì đó là lúc mặt hàng có thể được mua.
Nhiều itemset khác biệt lớn nhất chứa các mặt hàng ra mắt vào cuối kỳ quan sát (ví dụ dòng PAISLEY PARK), mà phần lớn khách `occasional` đã ngừng mua từ trước.

Chuyển nhóm giữa hai bước (itemset; hàng là trước, cột là sau hiệu chỉnh cơ hội mua):

{md_table(both_classes.rename(index=CLASS_VN, columns=CLASS_VN).reset_index().rename(columns={"classification": "trước hiệu chỉnh / sau hiệu chỉnh"}))}

## 6. So với kết quả theo hóa đơn và ngưỡng

Các luật cùng định danh (vế trái, vế phải) được đối chiếu giữa phân loại ở mức hóa đơn (báo cáo trước) và phân loại mới (hàng: phân loại cũ; cột: phân loại mới):

{old_text}

{old_note}
Hai phân tích dùng đơn vị khác nhau (hóa đơn và khách), nên đây là so sánh về kết luận, không phải về cùng một đại lượng.

## 7. Độ nhạy

{md_table(sens_view)}

- Ở mọi cấu hình đã thử, luật khác biệt rõ luôn là thiểu số ({share.min():.1%} đến {share.max():.1%} số luật đủ bằng chứng), nhưng số lượng cụ thể thay đổi theo số tầng và ngưỡng support. Ở support thấp hơn nhiều luật rơi vào “không đủ bằng chứng” vì số khách có A của `occasional` quá ít.
- Số itemset “engaged cao hơn” nhạy với số tầng khi tầng quá thô (xem mục 3), nên chỉ đọc cấu hình đạt cân bằng.

## 8. Nhận xét

1. Ở mức **luật** (xác suất mua thêm B khi đã mua A), hai cụm nhìn chung **không khác biệt rõ** khi so các khách có cùng số mã ({rc["engaged_higher"]}/{testable:,} luật khác biệt). Kết quả này phù hợp với việc khác biệt về tập luật ở báo cáo trước chủ yếu đến từ ngưỡng và khối lượng mua, nhưng hai phân tích dùng đơn vị khác nhau (hóa đơn và khách) nên chưa chứng minh được điều đó.
2. Ở mức **itemset** (mức độ phổ biến), khác biệt lớn phần lớn do khối lượng mua ({crude_i:.0%} itemset có odds ratio thô ≥ {MIN_EFFECT}, còn {ic["engaged_higher"] / n_i:.0%} sau phân tầng, {icx["engaged_higher"] / n_i:.0%} sau khi thêm cơ hội mua). Phần còn lại cần kiểm tra thêm.
3. Vì vậy chưa có bằng chứng rằng hai cụm RFM có xu hướng mua kèm khác nhau. Dữ liệu phù hợp với việc hai cụm khác nhau về **mua bao nhiêu** và **mua khi nào** nhiều hơn là về **mua gì cùng nhau**, nhưng {icx["engaged_higher"]} itemset vẫn phổ biến hơn rõ ở `engaged` khi chỉ kiểm soát số mã. Chẩn đoán bổ sung (`reports/cluster_diagnostics_results.md`) cho thấy phần này đi kèm với số hóa đơn mỗi khách, một biến gần với Frequency dùng để phân cụm, nên không loại trừ được khác biệt thật ở mức itemset. Đây là mô tả tương quan trong dữ liệu quan sát, không phải quan hệ nhân quả.

## 9. Hạn chế

- Chỉ hai cụm; nhãn tính trên toàn kỳ quan sát. Kết luận **không bền** với cách chia Agglomerative k=2 nếu chỉ phân tầng theo số mã (xem `reports/cluster_robustness_results.md`); số hóa đơn mỗi khách là biến gây nhiễu còn lại, và khi phân tầng thêm theo biến này phần khác biệt biến mất ở cả hai cách chia (`reports/cluster_diagnostics_results.md`). Vì số hóa đơn gần như là đặc trưng Frequency dùng để phân cụm, điều đó không chứng minh hai cụm mua kèm giống nhau.
- Giỏ theo khách gộp mọi hóa đơn nên mất thứ tự thời gian; hai itemset cùng xuất hiện ở một khách không có nghĩa được mua cùng lúc.
- Phân tầng theo số mã chỉ kiểm soát khối lượng mua gần đúng; số hóa đơn, giá trị mua và thời gian hoạt động chưa được kiểm soát (ngoài hiệu chỉnh cơ hội mua theo ngày ra mắt).
- Hiệu chỉnh cơ hội mua dùng lần mua cuối của khách, vốn liên quan đến Recency (đặc trưng dùng để phân cụm), nên là phân tích độ nhạy hơn là ước lượng không chệch.
- Tập đối tượng lấy từ khách gộp chung ở support {p["support"]:.0%}; mặt hàng hiếm hoặc đặc trưng riêng của `occasional` có thể không lọt vào.
- Nhiều phép thử đồng thời được hiệu chỉnh bằng Benjamini–Hochberg theo từng nhóm itemset hoặc luật; các luật chia sẻ vế trái hoặc vế phải nên không độc lập, và khoảng tin cậy dựa trên xấp xỉ chuẩn của logarit odds ratio.
- Ngưỡng odds ratio {MIN_EFFECT}, α = {ALPHA}, support {p["support"]:.0%} và dung sai cân bằng {BALANCE_TOLERANCE} là các lựa chọn phân tích; độ nhạy ở mục 7.
- Không đánh giá khả năng gợi ý sản phẩm (thuộc Evaluation, AGENTS.md mục 8).

## 10. Tái lập

```powershell
python -m src.association.cluster_contrast         # phân tích (vài giây)
python -m src.association.cluster_contrast_report  # biểu đồ và báo cáo này
python -m unittest discover -s tests -v
```

Môi trường: Python {s["versions"]["python"]}, pandas {s["versions"]["pandas"]}, numpy {s["versions"]["numpy"]}. Thời gian chạy phân tích: {s["seconds"]:.1f} giây.
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def breadth_by_cluster_values(out=OUT):
    """Per-customer distinct-product counts by cluster, rebuilt from the saved strata table is not possible; recompute from data."""
    from .transactions import TransactionDB, load_cleaned
    from .segments import (
        SEGMENTS_PATH,
        RFM_PATH,
        load_segments,
        name_segments,
        segment_databases,
        KNOWN,
    )
    from .cluster_contrast import customer_baskets, customer_arm

    db = TransactionDB.from_dataframe(load_cleaned())
    seg = load_segments()
    names = name_segments(seg, pd.read_csv(RFM_PATH, dtype={"CustomerID": "string"}))
    cdb = customer_baskets(segment_databases(db, seg, names)[KNOWN])
    arm = customer_arm(cdb, seg, names)
    sizes = np.array([len(b) for b in cdb.baskets])
    return {"engaged": sizes[arm == 0], "occasional": sizes[arm == 1]}


def run(out=OUT, report=REPORT):
    t = load(out)
    figures = {
        "breadth": fig_breadth(t, breadth_by_cluster_values(out)),
        "ladder": fig_ladder(t),
        "volcano": fig_volcano(t),
    }
    path = write_report(t, figures, report)
    print(f"Wrote {path} and {len(figures)} figures in {FIG}")
    return figures


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
