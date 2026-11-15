"""Diagnostic: does purchase frequency (number of invoices) explain the engaged-higher itemsets and the sensitivity to the split?

The customer-level contrast stratifies only by number of distinct products. This adds the number of invoices per customer as a
second stratification variable (joint strata = product-breadth bins x invoice-count bins, both cut at quantiles of all known
customers) and re-runs the same contrast, for the primary split and for the alternative split of src.association.cluster_robustness.
Diagnostic only: the bin counts below were fixed before running; nothing here changes the primary analysis.

Run after src.association.cluster_robustness:  python -m src.association.cluster_diagnostics
"""

from pathlib import Path
from collections import Counter
import argparse
import math

import numpy as np
import pandas as pd

from . import cluster_contrast as cc
from . import cluster_robustness as rb
from .apriori import apriori
from .cluster_report import md_table
from .rules import generate_rules
from .segments import RFM_PATH, KNOWN, load_segments, name_segments, segment_databases
from .transactions import TransactionDB, load_cleaned

OUT = Path("results/metrics/cluster_diagnostics")
REPORT = Path("reports/cluster_diagnostics_results.md")
BREADTH_BINS, INVOICE_BINS = 10, 5  # primary joint strata, fixed before running
SENSITIVITY_BINS = ((20, 5), (10, 10))


def invoice_counts(db, customers):
    """Number of invoices per customer, in the order of `customers`."""
    n = Counter(db.customers)
    return np.array([n[c] for c in customers])


def joint_strata(breadth, invoices, n_breadth, n_invoice):
    """Compact joint stratum id (breadth quantile bin x invoice-count quantile bin), cut at quantiles of all customers."""

    def bins(x, k):
        inner = np.unique(np.quantile(x, np.linspace(0, 1, k + 1))[1:-1])
        return np.digitize(x, inner, right=False)

    raw = bins(breadth, n_breadth) * (n_invoice + 1) + bins(invoices, n_invoice)
    _, compact = np.unique(raw, return_inverse=True)
    return compact


def invoice_gap(invoices, arm, stratum):
    """Customer-weighted mean |ln(median invoices engaged / occasional)| inside strata (0 = balanced), like cluster_contrast.balance_gap."""
    gaps, weights = [], []
    for s in np.unique(stratum):
        e, o = invoices[(stratum == s) & (arm == 0)], invoices[(stratum == s) & (arm == 1)]
        if len(e) and len(o):
            gaps.append(abs(math.log(np.median(e) / np.median(o))))
            weights.append(len(e) + len(o))
    return float(np.average(gaps, weights=weights)) if gaps else float("nan")


def contrast_joint(cdb, arm, stratum, launch, apply_exposure, support=cc.SUPPORT):
    n_used = int(stratum.max()) + 1
    codes = arm * n_used + stratum
    counts = apriori(cdb, support, max_len=cc.MAX_LEN)
    itemsets = sorted(k for k in counts if len(k) >= 2)
    rules = generate_rules(
        counts,
        cdb,
        cc.REFERENCE["min_confidence"],
        max_consequent_len=1,
        min_lift=cc.REFERENCE["min_lift"],
    )
    return (
        cc.contrast_itemsets(cdb, codes, n_used, itemsets, launch, apply_exposure, arm),
        cc.contrast_rules(cdb, codes, n_used, rules, launch, apply_exposure, arm),
        n_used,
    )


def prepare(config_id, db, rfm, segments_dir=rb.OUT):
    seg = load_segments(Path(segments_dir) / config_id / "segments.csv")
    names = name_segments(seg, rfm)
    known = segment_databases(db, seg, names)[KNOWN]
    cdb = cc.customer_baskets(known)
    arm = cc.customer_arm(cdb, seg, names)
    return cdb, arm, invoice_counts(known, cdb.customers)


def run(
    config_ids=(rb.PRIMARY_ID, *rb.DEFAULT_ALTERNATIVES),
    input_path=cc.CLEANED_PATH,
    rfm_path=RFM_PATH,
    out=OUT,
    report=REPORT,
):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    db = TransactionDB.from_dataframe(load_cleaned(input_path))
    rfm = pd.read_csv(rfm_path, dtype={"CustomerID": "string"})
    launch = cc.item_first_dates(db)
    rows = []
    for cid in config_ids:
        cdb, arm, inv = prepare(cid, db, rfm)
        breadth = np.array([len(b) for b in cdb.baskets])
        configs = [("breadth only (primary analysis)", None)] + [
            (f"breadth {nb} x invoices {ni}", (nb, ni))
            for nb, ni in ((BREADTH_BINS, INVOICE_BINS), *SENSITIVITY_BINS)
        ]
        for label, bins in configs:
            if bins is None:
                n_strata = cc.choose_strata(cdb, arm)[0]
                stratum = cc.breadth_strata(cdb, n_strata)[2]
            else:
                stratum = joint_strata(breadth, inv, *bins)
            gap = invoice_gap(inv, arm, stratum)
            for exposure in (False, True):
                items, rules, n_used = contrast_joint(cdb, arm, stratum, launch, exposure)
                ic, rc = cc.class_counts(items), cc.class_counts(rules)
                testable = sum(rc.values()) - rc["insufficient"]
                rows.append(
                    dict(
                        config_id=cid,
                        strata=label,
                        strata_used=n_used,
                        invoice_gap=gap,
                        exposure_adjusted=exposure,
                        itemsets_tested=len(items),
                        itemsets_engaged_higher=ic["engaged_higher"],
                        itemsets_occasional_higher=ic["occasional_higher"],
                        rules_tested=len(rules),
                        rules_testable=testable,
                        rules_engaged_higher=rc["engaged_higher"],
                        rules_occasional_higher=rc["occasional_higher"],
                        rules_insufficient=rc["insufficient"],
                        itemset_or_median=float(items.or_mh.median()),
                        itemset_crude_or_median=float(items.crude_or.median()),
                    )
                )
                print(
                    f"{cid} | {label} | exposure={exposure}: invoice_gap={gap:.3f} itemsets eh={ic['engaged_higher']} rules eh={rc['engaged_higher']}/{testable}",
                    flush=True,
                )
    table = pd.DataFrame(rows)
    table.to_csv(out / "invoice_frequency_diagnostic.csv", index=False)
    write_report(table, report)
    return table


def write_report(table, path=REPORT):
    view = pd.DataFrame(
        {
            "Cách chia": table.config_id.str.replace("log1p_standardized_", ""),
            "Tầng": table.strata,
            "Số tầng": table.strata_used,
            "Lệch số hóa đơn trong tầng": table.invoice_gap.map("{:.2f}".format),
            "Hiệu chỉnh cơ hội mua": np.where(table.exposure_adjusted, "có", "không"),
            "Itemset engaged cao hơn": [
                f"{a}/{b}" for a, b in zip(table.itemsets_engaged_higher, table.itemsets_tested)
            ],
            "Luật khác biệt rõ": [
                f"{a + b}/{c}"
                for a, b, c in zip(
                    table.rules_engaged_higher, table.rules_occasional_higher, table.rules_testable
                )
            ],
        }
    )
    base = table[table.strata.str.startswith("breadth only") & ~table.exposure_adjusted]
    joint = table[~table.strata.str.startswith("breadth only") & ~table.exposure_adjusted]

    def rng(x):
        lo, hi = int(x.min()), int(x.max())
        return str(lo) if lo == hi else f"{lo} đến {hi}"

    parts = []
    for cid in table.config_id.unique():
        b, j = base[base.config_id == cid].iloc[0], joint[joint.config_id == cid]
        parts.append(
            f"- `{cid}`: chỉ phân tầng theo số mã, còn {b.itemsets_engaged_higher}/{b.itemsets_tested} itemset engaged cao hơn và {b.rules_engaged_higher + b.rules_occasional_higher}/{b.rules_testable} luật khác biệt rõ "
            f"(chưa hiệu chỉnh cơ hội mua, cùng điều kiện với các cấu hình bên dưới); thêm số hóa đơn vào tầng: itemset engaged cao hơn {rng(j.itemsets_engaged_higher)}, "
            f"luật khác biệt rõ {rng(j.rules_engaged_higher + j.rules_occasional_higher)} qua {len(j)} cấu hình tầng; "
            f"độ lệch số hóa đơn trong tầng giảm từ {b.invoice_gap:.2f} xuống {j.invoice_gap.min():.2f} đến {j.invoice_gap.max():.2f}."
        )
    interpretation = (
        "\n".join(parts)
        + "\n\nNhư vậy phần khác biệt itemset còn lại ở phân tích chính, và sự nhạy cảm với cách chia ở báo cáo độ bền, gần như hoàn toàn đi kèm với tần suất mua: "
        "phân tầng chỉ theo số mã để lại độ lệch số hóa đơn lớn giữa hai cụm. Điều này **không** chứng minh hai cụm có xu hướng mua kèm giống nhau; xem hạn chế bên dưới."
    )
    text = f"""# Chẩn đoán: tần suất mua (số hóa đơn) có giải thích khác biệt còn lại không?

Báo cáo tự động từ `python -m src.association.cluster_diagnostics`; số liệu trong `results/metrics/cluster_diagnostics/invoice_frequency_diagnostic.csv`.

## 1. Câu hỏi
Phân tích chính chỉ phân tầng theo số mã sản phẩm khác nhau mỗi khách. Khách `engaged` còn mua **nhiều hóa đơn hơn**, nên nếu số hóa đơn ảnh hưởng đến việc có mua một itemset hay không,
phần khác biệt còn lại có thể đến từ tần suất mua chứ không phải từ xu hướng mua kèm. Phân tích dưới đây phân tầng chung theo số mã **và** số hóa đơn (cắt theo phân vị của mọi khách có ID)
và chạy lại đúng phép đối chiếu. Số ô phân tầng ({BREADTH_BINS} × {INVOICE_BINS}) được đặt trước khi chạy; hai cấu hình lân cận chỉ để xem độ nhạy.
Đây là chẩn đoán, không thay đổi phân tích chính.

## 2. Kết quả
Cột “Lệch số hóa đơn trong tầng” là độ lệch trung vị số hóa đơn giữa hai cụm còn lại trong tầng (0 là cân bằng).

{md_table(view)}

## 3. Diễn giải
{interpretation}

## 4. Hạn chế
- **Số hóa đơn gần như chính là đặc trưng Frequency dùng để phân cụm.** Khi so các khách có cùng số hóa đơn, phần khác biệt còn lại chỉ có thể đến từ Recency, Monetary và hành vi khác, nên việc “khác biệt biến mất” một phần là hệ quả của cách phân cụm, không chỉ là bằng chứng về hành vi mua kèm.
- Số hóa đơn và số mã khác nhau tương quan mạnh nên các tầng chung có thể thưa; tầng thiếu một trong hai cụm không đóng góp vào ước lượng.
- Chưa kiểm soát giá trị mua và thời gian hoạt động; hiệu chỉnh cơ hội mua dùng lần mua cuối, liên quan đến Recency.
- Mô tả tương quan trong dữ liệu quan sát, không phải quan hệ nhân quả.
"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
