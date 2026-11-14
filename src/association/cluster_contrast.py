"""Threshold-free contrast of the two customer clusters on customer baskets, adjusted for purchase breadth.

Unit of analysis: one basket per known customer = every StockCode that customer ever bought. A customer belongs to exactly
one cluster, so customers are independent units and 2x2 tests are valid (invoices of one customer are not independent).

Why stratify: engaged customers buy far more distinct products than occasional ones, so any itemset looks "more common"
among them. Customers are therefore split into strata of distinct-product count (quantiles of all known customers) and the
clusters are compared inside each stratum with the Mantel-Haenszel estimator and the Cochran-Mantel-Haenszel test.

Itemsets are enumerated once on the pooled known customers (not per cluster) and then measured in BOTH clusters without
any threshold. Rules A => B are compared through P(B | A) among customers who bought A.

Run from the repository root:  python -m src.association.cluster_contrast
"""

from pathlib import Path
import argparse
import json
import math
import platform
from time import perf_counter

import numpy as np
import pandas as pd

from .transactions import TransactionDB, load_cleaned, CLEANED_PATH
from .apriori import apriori
from .rules import generate_rules
from .robustness import itemset_bitmap
from .cluster_arm import bitmap_to_bool, REFERENCE
from .segments import (
    SEGMENTS_PATH,
    RFM_PATH,
    load_segments,
    name_segments,
    segment_databases,
    ENGAGED,
    KNOWN,
)

OUT = Path("results/metrics/cluster_contrast")
OLD_COMPARISON = Path("results/metrics/cluster_association/rule_comparison.csv")
SUPPORT, N_STRATA, MAX_LEN = 0.03, 5, 3
STRATA_CANDIDATES, BALANCE_TOLERANCE = (5, 10, 20, 40, 80), 0.05
SUPPORT_SENSITIVITY = (0.02, 0.05)
ALPHA, MIN_EFFECT, MIN_GROUP = 0.05, 1.5, 30
CLASSES = ("engaged_higher", "occasional_higher", "no_clear_difference", "insufficient")


def customer_baskets(db):
    """One basket per customer: the union of the item ids of all the customer's invoices (item ids unchanged)."""
    merged, last = {}, {}
    for customer, basket, date in zip(db.customers, db.baskets, db.dates):
        if customer is None:
            raise ValueError("Customer baskets need labelled invoices only")
        merged.setdefault(customer, set()).update(basket)
        last[customer] = max(last.get(customer, date), date)
    ids = sorted(merged)
    return TransactionDB(
        [frozenset(merged[c]) for c in ids], db.items, db.labels, ids, ids, [last[c] for c in ids]
    )


def item_first_dates(db):
    """First invoice date of every item id over ALL invoices (also those without CustomerID): when it could first be bought."""
    first = {}
    for basket, date in zip(db.baskets, db.dates):
        for i in basket:
            if i not in first or date < first[i]:
                first[i] = date
    return np.array(
        [first[i] if i in first else pd.Timestamp.max for i in range(len(db.items))],
        dtype="datetime64[ns]",
    )


def customer_arm(cdb, segments, names):
    """0 = engaged, 1 = occasional for each customer basket (join by CustomerID)."""
    label = dict(zip(segments.CustomerID.astype(str), segments.cluster))
    return np.array([0 if names[label[c]] == ENGAGED else 1 for c in cdb.customers])


def breadth_strata(cdb, n_strata=N_STRATA):
    """Stratum of each customer by number of distinct products, cut at quantiles of all known customers."""
    breadth = np.array([len(b) for b in cdb.baskets])
    inner = np.unique(np.quantile(breadth, np.linspace(0, 1, n_strata + 1))[1:-1])
    return breadth, inner, np.digitize(breadth, inner, right=False)


def balance_gap(breadth, arm, stratum):
    """Residual breadth imbalance inside strata: customer-weighted mean |ln(median engaged / median occasional)|.

    0 means the two clusters have the same median number of distinct products in every stratum. Used to choose the number
    of strata from covariate balance only, never from the outcome of any itemset or rule.
    """
    gaps, weights = [], []
    for s in np.unique(stratum):
        e, o = breadth[(stratum == s) & (arm == 0)], breadth[(stratum == s) & (arm == 1)]
        if len(e) and len(o):
            gaps.append(abs(math.log(np.median(e) / np.median(o))))
            weights.append(len(e) + len(o))
    return float(np.average(gaps, weights=weights)) if gaps else float("nan")


def choose_strata(cdb, arm, candidates=STRATA_CANDIDATES, tolerance=BALANCE_TOLERANCE):
    """Smallest candidate number of strata whose residual breadth gap is within the tolerance (else the finest)."""
    rows = []
    for k in candidates:
        breadth, inner, stratum = breadth_strata(cdb, k)
        rows.append(
            dict(
                strata_requested=k,
                strata_used=int(stratum.max()) + 1,
                balance_gap=balance_gap(breadth, arm, stratum),
            )
        )
    table = pd.DataFrame(rows)
    ok = table[table.balance_gap <= tolerance]
    return int(ok.strata_requested.iloc[0]) if len(ok) else int(
        table.strata_requested.iloc[-1]
    ), table


def benjamini_hochberg(p):
    p = np.asarray(p, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


def mantel_haenszel(a, b, c, d):
    """Per-stratum 2x2 tables: rows engaged/occasional, columns has/has-not (a, b = engaged; c, d = occasional).

    Returns the Mantel-Haenszel common odds ratio (>1: engaged more likely), its Robins-Breslow-Greenland 95% interval and the
    Cochran-Mantel-Haenszel p-value (continuity corrected). Strata missing one cluster carry no information and are dropped.
    A Haldane 0.5 correction is applied to the retained strata only when the odds ratio would otherwise be 0 or infinite.
    """
    a, b, c, d = (np.asarray(x, dtype=float) for x in (a, b, c, d))
    keep = ((a + b) > 0) & ((c + d) > 0) & ((a + b + c + d) >= 2)
    a, b, c, d = a[keep], b[keep], c[keep], d[keep]
    out = dict(
        or_mh=np.nan,
        ci_lo=np.nan,
        ci_hi=np.nan,
        chi2=0.0,
        p=1.0,
        haldane=False,
        strata_used=int(keep.sum()),
    )
    if not keep.any():
        return out
    n = a + b + c + d
    n1, n2, m1, m2 = a + b, c + d, a + c, b + d
    variance = (n1 * n2 * m1 * m2 / (n**2 * (n - 1))).sum()
    if variance > 0:
        out["chi2"] = max(abs((a - n1 * m1 / n).sum()) - 0.5, 0.0) ** 2 / variance
        out["p"] = math.erfc(math.sqrt(out["chi2"] / 2))
    r, s = a * d / n, b * c / n
    if r.sum() == 0 or s.sum() == 0:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
        n = a + b + c + d
        r, s = a * d / n, b * c / n
        out["haldane"] = True
    big_r, big_s = r.sum(), s.sum()
    pp, qq = (a + d) / n, (b + c) / n
    var_ln = (
        (pp * r).sum() / (2 * big_r**2)
        + (pp * s + qq * r).sum() / (2 * big_r * big_s)
        + (qq * s).sum() / (2 * big_s**2)
    )
    ln = math.log(big_r / big_s)
    se = math.sqrt(var_ln)
    out.update(or_mh=math.exp(ln), ci_lo=math.exp(ln - 1.96 * se), ci_hi=math.exp(ln + 1.96 * se))
    return out


def crude_odds_ratio(has_e, n_e, has_o, n_o):
    a, b, c, d = has_e, n_e - has_e, has_o, n_o - has_o
    if min(a, b, c, d) == 0:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    return (a * d) / (b * c)


def classify(row, alpha=ALPHA, min_effect=MIN_EFFECT, min_group=MIN_GROUP):
    if min(row["n_engaged"], row["n_occasional"]) < min_group or not np.isfinite(row["or_mh"]):
        return "insufficient"
    clear = row["q"] < alpha and (row["ci_lo"] > 1 or row["ci_hi"] < 1)
    if clear and row["or_mh"] >= min_effect:
        return "engaged_higher"
    if clear and row["or_mh"] <= 1 / min_effect:
        return "occasional_higher"
    return "no_clear_difference"


def stratified_row(has, totals, n_strata):
    """has/totals: counts indexed by arm * n_strata + stratum (arm 0 = engaged)."""
    he, ho = has[:n_strata], has[n_strata:]
    ne, no = totals[:n_strata], totals[n_strata:]
    row = mantel_haenszel(he, ne - he, ho, no - ho)
    row.update(
        has_engaged=int(he.sum()),
        has_occasional=int(ho.sum()),
        n_engaged=int(ne.sum()),
        n_occasional=int(no.sum()),
    )
    row["crude_or"] = crude_odds_ratio(he.sum(), ne.sum(), ho.sum(), no.sum())
    row["share_engaged"] = row["has_engaged"] / row["n_engaged"] if row["n_engaged"] else np.nan
    row["share_occasional"] = (
        row["has_occasional"] / row["n_occasional"] if row["n_occasional"] else np.nan
    )
    return row


def eligible(cdb, launch, itemset):
    """Customers who were still buying on or after the day the newest item of `itemset` first appeared (None = everyone)."""
    if launch is None:
        return None
    if getattr(cdb, "_date_array", None) is None:
        cdb._date_array = np.array(cdb.dates, dtype="datetime64[ns]")
    return cdb._date_array >= max(launch[i] for i in itemset)


def exposure_columns(cdb, arm, launch, itemset):
    """Newest item's first sale date and the share of each cluster whose last purchase came before it (no chance to buy)."""
    elig = eligible(cdb, launch, itemset)
    return dict(
        launch_date=max(launch[i] for i in itemset),
        no_chance_engaged=float(1 - elig[arm == 0].mean()),
        no_chance_occasional=float(1 - elig[arm == 1].mean()),
    )


def contrast_itemsets(cdb, codes, n_strata, itemsets, launch=None, apply_exposure=False, arm=None):
    all_totals = np.bincount(codes, minlength=2 * n_strata)
    rows = []
    for itemset in itemsets:
        vec = bitmap_to_bool(itemset_bitmap(cdb, itemset), cdb.n)
        elig = eligible(cdb, launch, itemset)
        totals = all_totals
        if elig is not None and apply_exposure:
            totals, vec = np.bincount(codes[elig], minlength=2 * n_strata), vec & elig
        row = stratified_row(np.bincount(codes[vec], minlength=2 * n_strata), totals, n_strata)
        if elig is not None:
            row.update(exposure_columns(cdb, arm, launch, itemset))
        row.update(
            itemset=" ".join(cdb.decode(itemset)),
            length=len(itemset),
            description=cdb.label(itemset),
        )
        rows.append(row)
    return finish(pd.DataFrame(rows))


def contrast_rules(cdb, codes, n_strata, rules, launch=None, apply_exposure=False, arm=None):
    """Rule A => C: among customers who bought A, is P(C | A) different between clusters at equal breadth?"""
    total_all = np.bincount(codes, minlength=2 * n_strata)
    rows = []
    for ant, cons in zip(rules.antecedent, rules.consequent):
        va = bitmap_to_bool(itemset_bitmap(cdb, ant), cdb.n)
        vac = bitmap_to_bool(itemset_bitmap(cdb, tuple(sorted(ant + cons))), cdb.n)
        vc = bitmap_to_bool(itemset_bitmap(cdb, cons), cdb.n)
        elig = eligible(cdb, launch, tuple(ant + cons))
        exposure = exposure_columns(cdb, arm, launch, tuple(ant + cons)) if elig is not None else {}
        if elig is not None and apply_exposure:
            va, vac, vc = va & elig, vac & elig, vc & elig
        else:
            elig = None
        row = stratified_row(
            np.bincount(codes[vac], minlength=2 * n_strata),
            np.bincount(codes[va], minlength=2 * n_strata),
            n_strata,
        )
        cons_e = np.bincount(codes[vc], minlength=2 * n_strata)
        pop = total_all if elig is None else np.bincount(codes[elig], minlength=2 * n_strata)
        pe = cons_e[:n_strata].sum() / pop[:n_strata].sum() if pop[:n_strata].sum() else np.nan
        po = cons_e[n_strata:].sum() / pop[n_strata:].sum() if pop[n_strata:].sum() else np.nan
        row.update(
            antecedent=" ".join(cdb.decode(ant)),
            consequent=" ".join(cdb.decode(cons)),
            antecedent_desc=cdb.label(ant),
            consequent_desc=cdb.label(cons),
            confidence_engaged=row.pop("share_engaged"),
            confidence_occasional=row.pop("share_occasional"),
        )
        row.update(exposure)
        row["consequent_share_engaged"], row["consequent_share_occasional"] = pe, po
        row["lift_engaged"] = row["confidence_engaged"] / pe if pe else np.nan
        row["lift_occasional"] = row["confidence_occasional"] / po if po else np.nan
        rows.append(row)
    return finish(pd.DataFrame(rows))


def finish(frame):
    if frame.empty:
        return frame.assign(q=[], classification=[])
    frame["q"] = benjamini_hochberg(frame.p.to_numpy())
    frame["classification"] = frame.apply(classify, axis=1)
    return frame


def analyse(
    cdb, arm, support=SUPPORT, n_strata=N_STRATA, max_len=MAX_LEN, launch=None, apply_exposure=False
):
    """Pooled itemsets/rules at `support` over all known customers, contrasted between clusters inside breadth strata."""
    _, _, stratum = breadth_strata(cdb, n_strata)
    n_used = int(stratum.max()) + 1
    codes = arm * n_used + stratum
    counts = apriori(cdb, support, max_len=max_len)
    itemsets = sorted(k for k in counts if len(k) >= 2)
    rules = generate_rules(
        counts,
        cdb,
        REFERENCE["min_confidence"],
        max_consequent_len=1,
        min_lift=REFERENCE["min_lift"],
    )
    return (
        contrast_itemsets(cdb, codes, n_used, itemsets, launch, apply_exposure, arm),
        contrast_rules(cdb, codes, n_used, rules, launch, apply_exposure, arm),
        n_used,
        len(counts),
    )


def class_counts(frame):
    vc = frame.classification.value_counts()
    return {c: int(vc.get(c, 0)) for c in CLASSES}


def compare_with_invoice_level(rules, old_path=OLD_COMPARISON):
    """Cross-tab of the earlier invoice-level categories against the new customer-level classification."""
    if not Path(old_path).exists():
        return None
    old = pd.read_csv(old_path, dtype=str)[["antecedent", "consequent", "category"]]
    merged = rules.merge(old, on=["antecedent", "consequent"], how="left")
    merged["category"] = merged.category.fillna("not_in_invoice_level_union")
    return pd.crosstab(merged.category, merged.classification).reindex(
        columns=list(CLASSES), fill_value=0
    )


def run(
    input_path=CLEANED_PATH,
    segments_path=SEGMENTS_PATH,
    rfm_path=RFM_PATH,
    out=OUT,
    compare_old=True,
):
    """compare_old=False skips the cross-tab with the invoice-level K-Means result (invalid for another partition)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = perf_counter()
    db = TransactionDB.from_dataframe(load_cleaned(input_path))
    segments = load_segments(segments_path)
    rfm = pd.read_csv(rfm_path, dtype={"CustomerID": "string"})
    names = name_segments(segments, rfm)
    cdb = customer_baskets(segment_databases(db, segments, names)[KNOWN])
    arm = customer_arm(cdb, segments, names)
    n_strata, balance = choose_strata(cdb, arm)
    breadth, inner, stratum = breadth_strata(cdb, n_strata)
    balance.to_csv(out / "strata_balance.csv", index=False)
    print(
        f"Customers: {cdb.n} (engaged {int((arm == 0).sum())}, occasional {int((arm == 1).sum())}); "
        f"{n_strata} strata chosen by breadth balance (gap <= {BALANCE_TOLERANCE})",
        flush=True,
    )

    breadth_table = pd.DataFrame(
        {
            "arm": np.where(arm == 0, "engaged", "occasional"),
            "stratum": stratum,
            "distinct_products": breadth,
        }
    )
    strata = (
        breadth_table.groupby(["stratum", "arm"])
        .distinct_products.agg(["size", "min", "max", "median"])
        .reset_index()
    )
    strata.to_csv(out / "breadth_strata.csv", index=False)
    breadth_table.groupby("arm").distinct_products.describe(
        percentiles=[0.1, 0.25, 0.5, 0.75, 0.9]
    ).to_csv(out / "breadth_by_cluster.csv")

    launch = item_first_dates(db)
    sensitivity, primary = [], {}
    neighbours = [
        k
        for k in STRATA_CANDIDATES
        if abs(STRATA_CANDIDATES.index(k) - STRATA_CANDIDATES.index(n_strata)) == 1
    ]
    configs = (
        [(SUPPORT, n_strata, False), (SUPPORT, n_strata, True)]
        + [(s, n_strata, False) for s in SUPPORT_SENSITIVITY]
        + [(SUPPORT, k, False) for k in neighbours]
    )
    for support, k, exposure in configs:
        t = perf_counter()
        items, rules, used, n_itemsets = analyse(
            cdb, arm, support, k, launch=launch, apply_exposure=exposure
        )
        row = dict(
            support=support,
            strata_requested=k,
            strata_used=used,
            exposure_adjusted=exposure,
            customer_min_count=cdb.min_count(support),
            pooled_itemsets=n_itemsets,
            itemsets_tested=len(items),
            rules_tested=len(rules),
            rules_crude_or_ge_threshold=int((rules.crude_or >= MIN_EFFECT).sum()),
            itemsets_crude_or_ge_threshold=int((items.crude_or >= MIN_EFFECT).sum()),
        )
        row.update({f"itemsets_{c}": v for c, v in class_counts(items).items()})
        row.update({f"rules_{c}": v for c, v in class_counts(rules).items()})
        sensitivity.append(row)
        print(
            f"  support {support:.0%} strata {k} exposure_adjusted={exposure}: itemsets {len(items)} {class_counts(items)}\n"
            f"      rules {len(rules)} {class_counts(rules)} ({perf_counter() - t:.1f}s)",
            flush=True,
        )
        if (support, k) == (SUPPORT, n_strata):
            primary[exposure] = (items, rules)
    items, rules = primary[False]
    items_x, rules_x = primary[True]
    items.to_csv(out / "itemset_contrast.csv", index=False)
    rules.to_csv(out / "rule_contrast.csv", index=False)
    items_x.to_csv(out / "itemset_contrast_exposure.csv", index=False)
    rules_x.to_csv(out / "rule_contrast_exposure.csv", index=False)
    pd.DataFrame(sensitivity).to_csv(out / "sensitivity.csv", index=False)
    cross = compare_with_invoice_level(rules) if compare_old else None
    if cross is not None:
        cross.to_csv(out / "old_vs_new_classification.csv")

    summary = {
        "unit": "one basket per known customer (all StockCodes ever bought)",
        "customers": {"engaged": int((arm == 0).sum()), "occasional": int((arm == 1).sum())},
        "parameters": dict(
            support=SUPPORT,
            max_len=MAX_LEN,
            strata=n_strata,
            strata_rule=f"smallest of {list(STRATA_CANDIDATES)} with balance gap <= {BALANCE_TOLERANCE}",
            balance_gap=float(balance.set_index("strata_requested").loc[n_strata, "balance_gap"]),
            alpha=ALPHA,
            min_effect_or=MIN_EFFECT,
            min_group=MIN_GROUP,
            min_confidence=REFERENCE["min_confidence"],
            min_lift=REFERENCE["min_lift"],
        ),
        "itemset_classes": class_counts(items),
        "rule_classes": class_counts(rules),
        "itemset_classes_exposure_adjusted": class_counts(items_x),
        "rule_classes_exposure_adjusted": class_counts(rules_x),
        "rules_tested": int(len(rules)),
        "itemsets_tested": int(len(items)),
        "versions": dict(
            python=platform.python_version(), pandas=pd.__version__, numpy=np.__version__
        ),
        "seconds": perf_counter() - t0,
    }
    (out / "cluster_contrast_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {k: summary[k] for k in ["customers", "itemset_classes", "rule_classes", "seconds"]},
            indent=2,
        )
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=CLEANED_PATH)
    p.add_argument("--segments", type=Path, default=SEGMENTS_PATH)
    p.add_argument("--rfm", type=Path, default=RFM_PATH)
    a = p.parse_args()
    run(a.input, a.segments, a.rfm)
