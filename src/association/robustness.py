from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .transactions import TransactionDB, load_cleaned, CLEANED_PATH
from .rules import decode_rules
from .experiments import REFERENCE, mine_reference, style, SURFACE, INK, MUTED, GRID

BLUE = "#2a78d6"


def itemset_bitmap(db, itemset):
    bits = db.bitmaps()
    bm = bits[itemset[0]]
    for i in itemset[1:]:
        bm &= bits[i]
    return bm


def count_itemset(db, itemset):
    return itemset_bitmap(db, itemset).bit_count()


def basket_indices(bitmap, n):
    raw = np.frombuffer(bitmap.to_bytes((n + 7) // 8, "little"), dtype=np.uint8)
    return np.flatnonzero(np.unpackbits(raw, bitorder="little")[:n])


def rule_customer_support(db, rules):
    """Per rule: invoices containing A and B, and how many distinct known customers those invoices come from.

    customer_support = distinct customers / distinct known customers in `db`. Invoices without CustomerID cannot be
    attributed to a customer, so they are excluded from the customer figures only.
    """
    codes = pd.factorize(pd.Series(db.customers, dtype=object))[0]
    n_customers = len(set(codes[codes >= 0]))
    rows = []
    for ant, cons, count in zip(rules.antecedent, rules.consequent, rules["count"]):
        idx = basket_indices(itemset_bitmap(db, tuple(sorted(ant + cons))), db.n)
        known = codes[idx][codes[idx] >= 0]
        customers = len(np.unique(known))
        rows.append(
            dict(
                antecedent=" ".join(db.decode(ant)),
                consequent=" ".join(db.decode(cons)),
                antecedent_desc=db.label(ant),
                consequent_desc=db.label(cons),
                invoices=int(count),
                known_invoices=len(known),
                customers=customers,
                customer_support=customers / n_customers,
                invoices_per_customer=len(known) / customers if customers else np.nan,
                unknown_id_invoice_share=1 - len(known) / count,
            )
        )
    return pd.DataFrame(rows), n_customers


def temporal_halves(db):
    """Split baskets into the earlier and later half by InvoiceDate (equal number of baskets)."""
    order = np.argsort(np.array(db.dates, dtype="datetime64[ns]"), kind="stable")
    early = np.zeros(db.n, dtype=bool)
    early[order[: db.n // 2]] = True
    return db.subset(early), db.subset(~early)


def holdout_metrics(rules, test_db):
    """Support, confidence and lift of rules mined on one period, measured only on baskets of the later period."""
    rows = []
    for ant, cons in zip(rules.antecedent, rules.consequent):
        both, a, c = (
            count_itemset(test_db, tuple(sorted(ant + cons))),
            count_itemset(test_db, ant),
            count_itemset(test_db, cons),
        )
        n = test_db.n
        conf = both / a if a else np.nan
        rows.append(
            dict(
                test_count=both,
                test_support=both / n,
                test_confidence=conf,
                test_lift=conf / (c / n) if a and c else np.nan,
            )
        )
    return pd.DataFrame(rows)


def temporal_stability(
    db,
    min_support=REFERENCE["min_support"],
    min_confidence=REFERENCE["min_confidence"],
    min_lift=REFERENCE["min_lift"],
):
    train, test = temporal_halves(db)
    c1, r1 = mine_reference(train, min_support, min_confidence, min_lift)
    c2, r2 = mine_reference(test, min_support, min_confidence, min_lift)
    key = lambda r: {(a, c) for a, c in zip(r.antecedent, r.consequent)}
    k1, k2 = key(r1), key(r2)
    held = holdout_metrics(r1, test)
    out = (
        decode_rules(r1, train)
        .join(held)
        .rename(
            columns={
                "count": "train_count",
                "support": "train_support",
                "confidence": "train_confidence",
                "lift": "train_lift",
            }
        )
    )
    out["also_a_test_rule"] = [(a, c) in k2 for a, c in zip(r1.antecedent, r1.consequent)]
    keep = [
        "antecedent",
        "consequent",
        "antecedent_desc",
        "consequent_desc",
        "train_count",
        "train_support",
        "train_confidence",
        "train_lift",
        "test_count",
        "test_support",
        "test_confidence",
        "test_lift",
        "also_a_test_rule",
    ]
    valid = out.test_lift.notna()
    summary = dict(
        cutoff_last_early_invoice=str(max(d for d in train.dates)),
        n_early=train.n,
        n_late=test.n,
        min_count_early=train.min_count(min_support),
        min_count_late=test.min_count(min_support),
        itemsets_early=len(c1),
        itemsets_late=len(c2),
        itemset_jaccard=len(set(c1) & set(c2)) / len(set(c1) | set(c2)),
        rules_early=len(k1),
        rules_late=len(k2),
        rule_jaccard=len(k1 & k2) / len(k1 | k2),
        share_early_rules_also_late_rules=len(k1 & k2) / len(k1),
        early_rules_with_test_lift_gt_1=float((out.test_lift[valid] > 1).mean()),
        early_rules_with_test_confidence_ge_threshold=float(
            (out.test_confidence[valid] >= min_confidence).mean()
        ),
        early_rules_with_no_test_support=int((out.test_count == 0).sum()),
        lift_spearman_early_vs_late=float(
            out.loc[valid, ["train_lift", "test_lift"]].corr(method="spearman").iloc[0, 1]
        ),
        median_train_lift=float(out.train_lift.median()),
        median_test_lift=float(out.test_lift.median()),
        median_train_confidence=float(out.train_confidence.median()),
        median_test_confidence=float(out.test_confidence.median()),
        mean_basket_size_early=float(np.mean([len(b) for b in train.baskets])),
        mean_basket_size_late=float(np.mean([len(b) for b in test.baskets])),
        unknown_id_share_early=float(np.mean([c is None for c in train.customers])),
        unknown_id_share_late=float(np.mean([c is None for c in test.customers])),
    )
    return out[keep], summary


def figure_customers(table, path):
    fig, ax = plt.subplots(figsize=(7, 5), facecolor=SURFACE)
    ax.scatter(
        table.known_invoices, table.customers, s=14, color=BLUE, alpha=0.55, edgecolors="none"
    )
    top = max(table.known_invoices.max(), table.customers.max())
    ax.plot([1, top], [1, top], color="#898781", linewidth=1, linestyle=":")
    ax.set_xscale("log")
    ax.set_yscale("log")
    style(
        ax,
        "Reference rules: distinct customers vs invoices",
        "Invoices with A and B (known customer, log)",
        "Distinct customers (log)",
    )
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    fig.tight_layout()
    fig.savefig(path, dpi=140, facecolor=SURFACE)
    plt.close(fig)


def figure_holdout(table, path):
    d = table.dropna(subset=["test_lift"])
    d = d[d.test_lift > 0]
    fig, ax = plt.subplots(figsize=(7, 5), facecolor=SURFACE)
    ax.scatter(d.train_lift, d.test_lift, s=14, color=BLUE, alpha=0.55, edgecolors="none")
    lo, hi = min(d.train_lift.min(), d.test_lift.min()), max(d.train_lift.max(), d.test_lift.max())
    ax.plot([lo, hi], [lo, hi], color="#898781", linewidth=1, linestyle=":")
    ax.axhline(1, color="#898781", linewidth=1)
    ax.set_xscale("log")
    ax.set_yscale("log")
    style(
        ax,
        "Earlier-period rules: lift in the later period",
        "Lift in the earlier half (log)",
        "Lift in the later half (log)",
    )
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    fig.tight_layout()
    fig.savefig(path, dpi=140, facecolor=SURFACE)
    plt.close(fig)


def run(input_path=CLEANED_PATH):
    metrics, figures = Path("results/metrics/association"), Path("results/figures/association")
    metrics.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    db = TransactionDB.from_dataframe(load_cleaned(input_path))
    _, rules = mine_reference(db)
    table, n_customers = rule_customer_support(db, rules)
    table.to_csv(metrics / "rules_customer_support.csv", index=False)
    holdout, temporal = temporal_stability(db)
    holdout.to_csv(metrics / "rules_temporal_holdout.csv", index=False)
    cs = dict(
        rules=len(table),
        known_customers=n_customers,
        median_invoices_per_customer=float(table.invoices_per_customer.median()),
        max_invoices_per_customer=float(table.invoices_per_customer.max()),
        spearman_invoices_vs_customers=float(
            table[["known_invoices", "customers"]].corr(method="spearman").iloc[0, 1]
        ),
        rules_with_fewer_than_50_customers=int((table.customers < 50).sum()),
        median_unknown_id_invoice_share=float(table.unknown_id_invoice_share.median()),
        rules_mostly_unknown_id_invoices=int((table.unknown_id_invoice_share > 0.5).sum()),
        overall_unknown_id_invoice_share=float(np.mean([c is None for c in db.customers])),
        min_customers=int(table.customers.min()),
        median_customers=float(table.customers.median()),
    )
    (metrics / "robustness_summary.json").write_text(
        json.dumps(dict(reference=REFERENCE, customer_support=cs, temporal=temporal), indent=2),
        encoding="utf-8",
    )
    figure_customers(table, figures / "association_customer_support.png")
    figure_holdout(holdout, figures / "association_temporal_holdout.png")
    print(json.dumps(dict(customer_support=cs, temporal=temporal), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Customer-level support and early/late-period stability of the reference rules"
    )
    parser.add_argument("--input", type=Path, default=CLEANED_PATH)
    run(parser.parse_args().input)
