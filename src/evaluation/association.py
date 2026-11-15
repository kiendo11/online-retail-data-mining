"""Recount supplied rules against actual baskets, globally and within each segment.

This evaluates rules; it does not mine missing Apriori/FP-Growth outputs.
"""

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd


def parse_items(value):
    items = json.loads(value) if isinstance(value, str) else value
    if not isinstance(items, (list, tuple, set, frozenset)) or not items:
        raise ValueError("Itemsets must be nonempty JSON arrays of StockCode strings")
    if any(not isinstance(x, str) or not x.strip() for x in items) or len(set(items)) != len(items):
        raise ValueError("Itemsets require unique nonblank string StockCodes")
    return frozenset(items)


def make_baskets(transactions):
    if transactions[["InvoiceNo", "StockCode"]].isna().any().any():
        raise ValueError("Missing InvoiceNo/StockCode")
    return transactions.groupby("InvoiceNo").StockCode.agg(frozenset)


def score_rules(rules, baskets):
    required = {"antecedents", "consequents"}
    if not required.issubset(rules.columns):
        raise ValueError(f"Missing columns: {required - set(rules.columns)}")
    n = len(baskets)
    if not n:
        raise ValueError("Cannot evaluate an empty basket population")
    inverted = {}
    for idx, basket in enumerate(baskets):
        for item in basket:
            inverted.setdefault(item, set()).add(idx)

    def occurrences(items):
        return set.intersection(*(inverted.get(item, set()) for item in items))

    rows, seen = [], set()
    for record in rules.to_dict("records"):
        a, b = parse_items(record["antecedents"]), parse_items(record["consequents"])
        if a & b:
            raise ValueError("Antecedent and consequent must be disjoint")
        key = (a, b)
        if key in seen:
            raise ValueError("Duplicate directed rule")
        seen.add(key)
        ia, ib = occurrences(a), occurrences(b)
        na, nb, nab = len(ia), len(ib), len(ia & ib)
        support = nab / n
        confidence = nab / na if na else np.nan
        lift = confidence / (nb / n) if na and nb else np.nan
        row = dict(
            antecedents=json.dumps(sorted(a)),
            consequents=json.dumps(sorted(b)),
            n_baskets=n,
            antecedent_count=na,
            consequent_count=nb,
            joint_count=nab,
            support=support,
            confidence=confidence,
            lift=lift,
            leverage=support - na * nb / n**2,
        )
        for metric in ["support", "confidence", "lift"]:
            if metric in record:
                supplied = float(record[metric])
                row[f"{metric}_supplied"] = supplied
                row[f"{metric}_matches"] = bool(
                    np.isclose(supplied, row[metric], rtol=1e-5, atol=1e-8, equal_nan=True)
                )
        rows.append(row)
    columns = [
        "antecedents",
        "consequents",
        "n_baskets",
        "antecedent_count",
        "consequent_count",
        "joint_count",
        "support",
        "confidence",
        "lift",
        "leverage",
    ]
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=columns)


def segmented_baskets(transactions, segments):
    if (
        segments[["CustomerID", "cluster"]].isna().any().any()
        or segments.CustomerID.duplicated().any()
    ):
        raise ValueError("Segment table must contain one nonmissing cluster per CustomerID")
    counts = transactions.groupby("InvoiceNo").CustomerID.nunique()
    if (counts > 1).any():
        raise ValueError("Invoice has multiple known customers")
    # Recover an invoice owner from its known rows, without splitting the basket.
    owners = transactions.dropna(subset=["CustomerID"])[
        ["InvoiceNo", "CustomerID"]
    ].drop_duplicates()
    owners = owners.merge(
        segments[["CustomerID", "cluster"]], on="CustomerID", how="left", validate="many_to_one"
    )
    all_baskets = make_baskets(transactions)
    groups = {
        str(label): all_baskets.loc[group.InvoiceNo].tolist()
        for label, group in owners.dropna(subset=["cluster"]).groupby("cluster")
    }
    matched = int(owners.cluster.notna().sum())
    return groups, dict(
        all_baskets=len(all_baskets),
        assigned_baskets=matched,
        unassigned_baskets=len(all_baskets) - matched,
        assigned_share=matched / len(all_baskets) if len(all_baskets) else 0,
    )


def run(transactions_path, rules_path, output, segments_path=None):
    output = Path(output)
    inputs = [Path(transactions_path).resolve(), Path(rules_path).resolve()]
    if segments_path:
        inputs.append(Path(segments_path).resolve())
    outputs = [output / n for n in ["rules_global.csv", "rules_by_cluster.csv", "coverage.json"]]
    if any(p.resolve() in inputs for p in outputs):
        raise ValueError("Output would overwrite input")
    tx = pd.read_csv(
        transactions_path,
        dtype={"InvoiceNo": "string", "StockCode": "string", "CustomerID": "string"},
    )
    rules = pd.read_csv(rules_path)
    global_scores = score_rules(rules, make_baskets(tx).tolist())
    output.mkdir(parents=True, exist_ok=True)
    global_scores.to_csv(output / "rules_global.csv", index=False)
    if segments_path:
        segments = pd.read_csv(segments_path, dtype={"CustomerID": "string", "cluster": "string"})
        groups, coverage = segmented_baskets(tx, segments)
        scores = []
        for label, baskets in groups.items():
            # Supplied metrics are global; never compare those to segment denominators.
            local = score_rules(rules[["antecedents", "consequents"]], baskets).assign(
                cluster=label
            )
            compared = local.merge(
                global_scores[["antecedents", "consequents", "support", "confidence", "lift"]],
                on=["antecedents", "consequents"],
                suffixes=("", "_global"),
                validate="one_to_one",
            )
            for metric in ["support", "confidence", "lift"]:
                compared[f"{metric}_delta"] = compared[metric] - compared[f"{metric}_global"]
            scores.append(compared)
        (
            pd.concat(scores, ignore_index=True) if scores else pd.DataFrame(columns=["cluster"])
        ).to_csv(output / "rules_by_cluster.csv", index=False)
        (output / "coverage.json").write_text(json.dumps(coverage, indent=2), encoding="utf-8")
    checks = [c for c in global_scores if c.endswith("_matches")]
    if checks and not global_scores[checks].all().all():
        raise ValueError(
            "Supplied rule metrics differ from actual baskets; inspect rules_global.csv"
        )
    return global_scores


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--transactions", type=Path, required=True)
    p.add_argument("--rules", type=Path, required=True)
    p.add_argument("--segments", type=Path)
    p.add_argument("--output", type=Path, default=Path("results/evaluation/association"))
    args = p.parse_args()
    run(args.transactions, args.rules, args.output, args.segments)
