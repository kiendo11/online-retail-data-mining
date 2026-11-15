"""Association rules per customer cluster, compared across clusters and with the global rules.

Run from the repository root:  python -m src.association.cluster_arm
Reads  data/processed/cleaned_transactions.csv, customer_segments.csv, customer_rfm.csv (all local, not committed).
Writes results/metrics/cluster_association/*.csv|json  (figures and report: src.association.cluster_report).
"""

from pathlib import Path
import argparse
import json
import platform
from time import perf_counter

import numpy as np
import pandas as pd

from .transactions import TransactionDB, load_cleaned, CLEANED_PATH
from .apriori import apriori
from .rules import generate_rules, decode_rules, itemsets_frame
from .experiments import REFERENCE
from .robustness import count_itemset, itemset_bitmap, rule_customer_support
from .segments import (
    SEGMENTS_PATH,
    RFM_PATH,
    load_segments,
    name_segments,
    segment_profile,
    segment_databases,
    ALL,
    KNOWN,
    ENGAGED,
    OCCASIONAL,
    SEGMENT_NAMES,
)

OUT = Path("results/metrics/cluster_association")
GROUPS = (ALL, KNOWN, ENGAGED, OCCASIONAL)
RELATIVE, ABSOLUTE = "relative", "absolute"


def key(ant, cons):
    return (tuple(ant), tuple(cons))


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else float("nan")


def mine(db, min_support=None, min_count=None):
    """Frequent itemsets (bitmap Apriori) and reference rules; thresholds given relatively or as an absolute count."""
    if min_count is not None:
        min_support = min_count / db.n
    counts = apriori(db, min_support)
    used = db.min_count(min_support)
    if min_count is not None and used != min_count:
        raise ValueError(f"min_count mismatch: {used} != {min_count}")
    rules = generate_rules(
        counts,
        db,
        REFERENCE["min_confidence"],
        max_consequent_len=1,
        min_lift=REFERENCE["min_lift"],
    )
    return counts, rules, used


def rule_keys(rules):
    return {key(a, c) for a, c in zip(rules.antecedent, rules.consequent)}


def mine_groups(dbs, mode):
    """Mine every group. relative: 1% of each group's own baskets. absolute: the count threshold of the known-ID base."""
    floor = dbs[KNOWN].min_count(REFERENCE["min_support"])
    results = {}
    for name in GROUPS:
        db = dbs[name]
        t = perf_counter()
        if mode == RELATIVE:
            results[name] = mine(db, min_support=REFERENCE["min_support"])
        else:
            results[name] = mine(db, min_count=floor)
        print(
            f"  {mode:8s} {name:10s} n={db.n:6d} min_count={results[name][2]:4d} itemsets={len(results[name][0]):5d} "
            f"rules={len(results[name][1]):5d} ({perf_counter() - t:.1f}s)",
            flush=True,
        )
    return results


def group_summary(dbs, relative, absolute):
    rows = []
    for name in GROUPS:
        db = dbs[name]
        sizes = np.array([len(b) for b in db.baskets])
        known = [c for c in db.customers if c is not None]
        rows.append(
            dict(
                group=name,
                invoices=db.n,
                invoice_share_of_all=db.n / dbs[ALL].n,
                customers=len(set(known)),
                invoices_without_id=db.n - len(known),
                distinct_items=int((db.item_counts > 0).sum()),
                basket_size_mean=sizes.mean(),
                basket_size_median=float(np.median(sizes)),
                min_count_relative=relative[name][2],
                itemsets_relative=len(relative[name][0]),
                rules_relative=len(relative[name][1]),
                relative_support_of_absolute_floor=absolute[name][2] / db.n,
                min_count_absolute=absolute[name][2],
                itemsets_absolute=len(absolute[name][0]),
                rules_absolute=len(absolute[name][1]),
            )
        )
    return pd.DataFrame(rows)


def overlap_table(results, mode):
    pairs = [
        (ENGAGED, OCCASIONAL),
        (ENGAGED, KNOWN),
        (OCCASIONAL, KNOWN),
        (KNOWN, ALL),
        (ENGAGED, ALL),
        (OCCASIONAL, ALL),
    ]
    rows = []
    for a, b in pairs:
        for what, sa, sb in [
            ("rules", rule_keys(results[a][1]), rule_keys(results[b][1])),
            ("itemsets", set(results[a][0]), set(results[b][0])),
        ]:
            both = sa & sb
            rows.append(
                dict(
                    mode=mode,
                    left=a,
                    right=b,
                    kind=what,
                    left_size=len(sa),
                    right_size=len(sb),
                    shared=len(both),
                    jaccard=jaccard(sa, sb),
                    share_of_left=len(both) / len(sa) if sa else np.nan,
                    share_of_right=len(both) / len(sb) if sb else np.nan,
                )
            )
    return pd.DataFrame(rows)


def evaluate(db, ant, cons):
    """Unthresholded support/confidence/lift of A=>B inside `db` (counts straight from bitmaps)."""
    both = count_itemset(db, tuple(sorted(ant + cons)))
    a, c = count_itemset(db, ant), count_itemset(db, cons)
    conf = both / a if a else np.nan
    lift = conf / (c / db.n) if a and c else np.nan
    return dict(
        count=both,
        antecedent_count=a,
        consequent_count=c,
        support=both / db.n,
        confidence=conf,
        lift=lift,
    )


def status(count, min_count, mined):
    if mined:
        return "mined"
    if count == 0:
        return "absent"
    return "infrequent" if count < min_count else "frequent_but_rule_filtered"


def compare_rules(dbs, results):
    """Union of the rules mined in the two clusters, each measured in both clusters without any threshold."""
    keys = {g: rule_keys(results[g][1]) for g in SEGMENT_NAMES}
    union = sorted(keys[ENGAGED] | keys[OCCASIONAL])
    base = dbs[KNOWN]
    rows = []
    for ant, cons in union:
        row = dict(
            antecedent=" ".join(base.decode(ant)),
            consequent=" ".join(base.decode(cons)),
            antecedent_desc=base.label(ant),
            consequent_desc=base.label(cons),
            ant_ids=ant,
            cons_ids=cons,
        )
        in_e, in_o = (ant, cons) in keys[ENGAGED], (ant, cons) in keys[OCCASIONAL]
        row["category"] = (
            "both" if in_e and in_o else ("engaged_only" if in_e else "occasional_only")
        )
        for g, mined in [(ENGAGED, in_e), (OCCASIONAL, in_o)]:
            m = evaluate(dbs[g], ant, cons)
            row.update({f"{k}_{g}": v for k, v in m.items()})
            row[f"n_baskets_{g}"] = dbs[g].n
            row[f"status_{g}"] = status(m["count"], results[g][2], mined)
        rows.append(row)
    table = pd.DataFrame(rows)
    table["delta_confidence"] = table.confidence_engaged - table.confidence_occasional
    table["delta_support"] = table.support_engaged - table.support_occasional
    table["delta_lift"] = table.lift_engaged - table.lift_occasional
    return table


def bitmap_to_bool(bitmap, n):
    raw = np.frombuffer(bitmap.to_bytes((n + 7) // 8, "little"), dtype=np.uint8)
    return np.unpackbits(raw, bitorder="little")[:n].astype(bool)


def bootstrap_rules(db, rules, reps, seed, chunk=250):
    """Customer-level bootstrap of confidence and lift for (ant_ids, cons_ids) pairs.

    Whole customers are resampled (all their invoices together) because one customer contributes several invoices.
    Invoices without CustomerID cannot occur here: the groups are built from labelled customers only.
    """
    rng = np.random.default_rng(seed)
    codes, uniques = pd.factorize(pd.Series(db.customers, dtype=object))
    if (codes < 0).any():
        raise ValueError("Bootstrap expects labelled customers only")
    weights = rng.multinomial(
        len(uniques), np.full(len(uniques), 1 / len(uniques)), size=reps
    ).astype(np.float32)[:, codes]
    conf = np.full((reps, len(rules)), np.nan, dtype=np.float32)
    lift = np.full_like(conf, np.nan)
    total = weights.sum(axis=1)
    for start in range(0, len(rules), chunk):
        part = rules[start : start + chunk]
        cols = []
        for ant, cons in part:
            for itemset in (tuple(sorted(ant + cons)), ant, cons):
                cols.append(bitmap_to_bool(itemset_bitmap(db, itemset), db.n))
        counts = weights @ np.stack(cols, axis=1).astype(np.float32)
        counts = counts.reshape(reps, len(part), 3)
        both, a, c = counts[..., 0], counts[..., 1], counts[..., 2]
        with np.errstate(divide="ignore", invalid="ignore"):
            cf = np.where(a > 0, both / a, np.nan)
            conf[:, start : start + len(part)] = cf
            lift[:, start : start + len(part)] = np.where(
                (a > 0) & (c > 0), cf / (c / total[:, None]), np.nan
            )
    return conf, lift


def interval(values, level=95):
    lo, hi = np.nanpercentile(values, [(100 - level) / 2, 100 - (100 - level) / 2], axis=0)
    return lo, hi


def add_bootstrap(table, dbs, reps, seed):
    """Add 95% bootstrap intervals for each cluster's confidence/lift and for their difference (engaged - occasional)."""
    pairs = list(zip(table.ant_ids, table.cons_ids))
    boot = {g: bootstrap_rules(dbs[g], pairs, reps, seed + i) for i, g in enumerate(SEGMENT_NAMES)}
    out = table.copy()
    for g in SEGMENT_NAMES:
        for j, metric in enumerate(["confidence", "lift"]):
            lo, hi = interval(boot[g][j])
            out[f"{metric}_{g}_lo"], out[f"{metric}_{g}_hi"] = lo, hi
    for j, metric in enumerate(["confidence", "lift"]):
        diff = boot[ENGAGED][j] - boot[OCCASIONAL][j]
        lo, hi = interval(diff)
        valid = np.isfinite(diff).mean(axis=0)
        lo, hi = np.where(valid >= 0.95, lo, np.nan), np.where(valid >= 0.95, hi, np.nan)
        out[f"delta_{metric}_lo"], out[f"delta_{metric}_hi"] = lo, hi
        out[f"delta_{metric}_excludes_0"] = (lo > 0) | (hi < 0)
    out["bootstrap_reps"] = reps
    return out


def random_customer_split(db, target_invoices, seed):
    """Randomly split labelled customers into two groups; the first gets about `target_invoices` invoices."""
    codes, uniques = pd.factorize(pd.Series(db.customers, dtype=object))
    per_customer = np.bincount(codes, minlength=len(uniques))
    order = np.random.default_rng(seed).permutation(len(uniques))
    cut = int(np.searchsorted(np.cumsum(per_customer[order]), target_invoices)) + 1
    first = np.zeros(len(uniques), dtype=bool)
    first[order[:cut]] = True
    mask = first[codes]
    return db.subset(mask), db.subset(~mask)


def random_baseline(dbs, seeds):
    """Cluster-free reference: the same known-ID invoices split by random customers into groups of matching invoice size."""
    rows = []
    base = dbs[KNOWN]
    target = dbs[OCCASIONAL].n
    for seed in range(seeds):
        small, large = random_customer_split(base, target, seed)
        (c1, r1, m1), (c2, r2, m2) = (
            mine(small, min_support=REFERENCE["min_support"]),
            mine(large, min_support=REFERENCE["min_support"]),
        )
        k1, k2 = rule_keys(r1), rule_keys(r2)
        rows.append(
            dict(
                seed=seed,
                small_invoices=small.n,
                large_invoices=large.n,
                small_customers=len({c for c in small.customers}),
                large_customers=len({c for c in large.customers}),
                small_rules=len(k1),
                large_rules=len(k2),
                shared_rules=len(k1 & k2),
                rule_jaccard=jaccard(k1, k2),
                itemset_jaccard=jaccard(set(c1), set(c2)),
            )
        )
        print(
            f"  random split seed {seed}: invoices {small.n}/{large.n} rules {len(k1)}/{len(k2)} jaccard={rows[-1]['rule_jaccard']:.3f}",
            flush=True,
        )
    return pd.DataFrame(rows)


def rules_long(dbs, results, mode):
    frames = []
    for name in GROUPS:
        raw = results[name][1]
        rules = decode_rules(raw, dbs[name])
        extra = ["customers", "customer_support", "invoices_per_customer"]
        if raw.empty:
            for column in extra + ["group_customers"]:
                rules[column] = pd.Series(dtype=float)
        else:
            support, n_customers = rule_customer_support(dbs[name], raw)
            for column in extra:
                rules[column] = support[column].to_numpy()
            rules["group_customers"] = n_customers
        rules.insert(0, "group", name)
        rules.insert(1, "mode", mode)
        rules["min_count"] = results[name][2]
        frames.append(rules)
    return pd.concat(frames, ignore_index=True)


def run(
    input_path=CLEANED_PATH,
    segments_path=SEGMENTS_PATH,
    rfm_path=RFM_PATH,
    reps=200,
    seeds=5,
    out=OUT,
    seed=0,
):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = perf_counter()
    db = TransactionDB.from_dataframe(load_cleaned(input_path))
    segments = load_segments(segments_path)
    rfm = pd.read_csv(rfm_path, dtype={"CustomerID": "string"})
    names = name_segments(segments, rfm)
    profile = segment_profile(segments, rfm, names)
    dbs = segment_databases(db, segments, names)
    print(
        f"Groups: {{ {', '.join(f'{k}: {v.n}' for k, v in dbs.items())} }}  names={names}",
        flush=True,
    )

    print(
        "Mining (reference parameters: min_support 1%, min_confidence 0.5, lift>=1, one-item consequent)",
        flush=True,
    )
    relative = mine_groups(dbs, RELATIVE)
    absolute = mine_groups(dbs, ABSOLUTE)

    summary_table = group_summary(dbs, relative, absolute)
    overlap = pd.concat(
        [overlap_table(relative, RELATIVE), overlap_table(absolute, ABSOLUTE)], ignore_index=True
    )
    comparison = compare_rules(dbs, relative)
    print(f"Bootstrapping {len(comparison)} rules x {reps} customer resamples", flush=True)
    t = perf_counter()
    comparison = add_bootstrap(comparison, dbs, reps, seed)
    print(f"  bootstrap {perf_counter() - t:.1f}s", flush=True)
    print("Random customer-split baseline", flush=True)
    baseline = random_baseline(dbs, seeds)

    comparison_out = comparison.drop(columns=["ant_ids", "cons_ids"])
    comparison_out.to_csv(out / "rule_comparison.csv", index=False)
    rules_long(dbs, relative, RELATIVE).to_csv(out / "rules_relative.csv", index=False)
    rules_long(dbs, absolute, ABSOLUTE).to_csv(out / "rules_absolute.csv", index=False)
    for name in GROUPS:
        itemsets_frame(relative[name][0], dbs[name]).assign(group=name).to_csv(
            out / f"itemsets_relative_{name}.csv", index=False
        )
    summary_table.to_csv(out / "group_summary.csv", index=False)
    profile.to_csv(out / "segment_profile.csv", index=False)
    overlap.to_csv(out / "overlap.csv", index=False)
    baseline.to_csv(out / "random_baseline.csv", index=False)

    cats = comparison.category.value_counts().to_dict()
    both = comparison[comparison.category == "both"]
    summary = {
        "parameters": dict(
            REFERENCE,
            max_consequent_len=1,
            algorithm="Apriori (bitmap)",
            absolute_min_count=relative_floor(dbs),
            bootstrap_reps=reps,
            random_seeds=seeds,
            bootstrap_seed=seed,
        ),
        "segment_names": {str(k): v for k, v in names.items()},
        "groups": {g: dbs[g].n for g in GROUPS},
        "rule_categories": {k: int(v) for k, v in cats.items()},
        "rule_union": int(len(comparison)),
        "rule_jaccard_clusters": float(
            overlap[
                (overlap["mode"] == RELATIVE)
                & (overlap.kind == "rules")
                & (overlap.left == ENGAGED)
                & (overlap.right == OCCASIONAL)
            ].jaccard.iloc[0]
        ),
        "random_rule_jaccard_mean": float(baseline.rule_jaccard.mean()),
        "random_rule_jaccard_min": float(baseline.rule_jaccard.min()),
        "random_rule_jaccard_max": float(baseline.rule_jaccard.max()),
        "shared_rules_delta_confidence_ci_excludes_0": int(both.delta_confidence_excludes_0.sum()),
        "shared_rules": int(len(both)),
        "versions": dict(
            python=platform.python_version(), pandas=pd.__version__, numpy=np.__version__
        ),
        "seconds": perf_counter() - t0,
    }
    (out / "cluster_association_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "groups",
                    "rule_categories",
                    "rule_jaccard_clusters",
                    "random_rule_jaccard_mean",
                    "shared_rules_delta_confidence_ci_excludes_0",
                    "shared_rules",
                ]
            },
            indent=2,
        )
    )
    return summary


def relative_floor(dbs):
    return dbs[KNOWN].min_count(REFERENCE["min_support"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=CLEANED_PATH)
    p.add_argument("--segments", type=Path, default=SEGMENTS_PATH)
    p.add_argument("--rfm", type=Path, default=RFM_PATH)
    p.add_argument("--reps", type=int, default=200)
    p.add_argument("--seeds", type=int, default=5)
    a = p.parse_args()
    run(a.input, a.segments, a.rfm, a.reps, a.seeds)
