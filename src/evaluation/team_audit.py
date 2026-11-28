"""Audit the actual team exports; write only evaluation results and local data.

Run from the project root: python -m src.evaluation.team_audit
No third-party mining implementation is substituted for the team's algorithms.
"""

import hashlib
import json
import platform
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from src.data.preprocessing import load_raw, clean_transactions, validate_clean
from src.clustering.rfm import build_rfm
from src.clustering.features import prepare_features, FEATURES
from src.clustering.experiments import fit_model
from src.association.transactions import TransactionDB
from src.association.apriori import apriori, apriori_classic
from src.association.fpgrowth import fpgrowth
from src.association.rules import generate_rules, decode_rules
from src.association.experiments import SUPPORTS, CONFIDENCES, rule_count_table
from src.association import robustness, cluster_arm, cluster_contrast, cluster_diagnostics
from src.association.segments import name_segments, segment_databases
from src.evaluation.association import score_rules, make_baskets, segmented_baskets

OUT = Path("results/evaluation/team_audit")
LOCAL = Path("data/processed/evaluation")
SOURCE = Path("results/metrics")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def segment_digest(path):
    frame = pd.read_csv(path, dtype={"CustomerID": str})[["CustomerID", "cluster"]]
    if frame.CustomerID.duplicated().any() or frame.isna().any().any():
        raise ValueError("Invalid segment export")
    data = frame.sort_values("CustomerID").to_csv(index=False, lineterminator="\n").encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def normal_rules(frame, catalog):
    """Convert this team's space-delimited exports, after checking actual codes."""
    if any(any(c.isspace() for c in code) for code in catalog):
        raise ValueError("Space-delimited export is ambiguous for this catalog")
    out = frame.copy()
    for src, dst in [("antecedent", "antecedents"), ("consequent", "consequents")]:
        values = []
        for value in out[src]:
            tokens = str(value).split()
            if not tokens or len(set(tokens)) != len(tokens) or not set(tokens) <= catalog:
                raise ValueError(f"Invalid exported StockCodes: {value}")
            values.append(json.dumps(sorted(tokens)))
        out[dst] = values
    return out


def compare_frames(a, b, keys, numeric=None):
    """Match by keys, never exported row order; reject duplicate or missing rows."""
    if a.duplicated(keys).any() or b.duplicated(keys).any():
        return False
    a = a.set_index(keys).sort_index()
    b = b.set_index(keys).sort_index()
    if not a.index.equals(b.index):
        return False
    cols = numeric if numeric is not None else [c for c in a if pd.api.types.is_numeric_dtype(a[c])]
    if any(c not in a or c not in b for c in cols):
        return False
    for c in cols:
        if not np.allclose(
            a[c].to_numpy(float), b[c].to_numpy(float), rtol=1e-6, atol=1e-8, equal_nan=True
        ):
            return False
    for c in ["classification", "category", "status_engaged", "status_occasional", "robust"]:
        if c in a and c in b and not a[c].equals(b[c]):
            return False
    return True


def frequency_diagnostic(db, rfm):
    """Use refitted local labels, so no customer-level source exports are bundled."""
    cc, cd = cluster_contrast, cluster_diagnostics
    launch = cc.item_first_dates(db)
    rows = []
    for algorithm in ["kmeans", "agglomerative"]:
        cid = f"log1p_standardized_{algorithm}_k2"
        cdb, arm, inv = cd.prepare(cid, db, rfm, segments_dir=LOCAL)
        breadth = np.array([len(b) for b in cdb.baskets])
        configs = [("breadth only (primary analysis)", None)] + [
            (f"breadth {nb} x invoices {ni}", (nb, ni))
            for nb, ni in ((cd.BREADTH_BINS, cd.INVOICE_BINS), *cd.SENSITIVITY_BINS)
        ]
        for label, bins in configs:
            strata = (
                cc.breadth_strata(cdb, cc.choose_strata(cdb, arm)[0])[2]
                if bins is None
                else cd.joint_strata(breadth, inv, *bins)
            )
            gap = cd.invoice_gap(inv, arm, strata)
            for exposure in (False, True):
                items, rules, n_used = cd.contrast_joint(cdb, arm, strata, launch, exposure)
                ic, rc = cc.class_counts(items), cc.class_counts(rules)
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
                        rules_testable=sum(rc.values()) - rc["insufficient"],
                        rules_engaged_higher=rc["engaged_higher"],
                        rules_occasional_higher=rc["occasional_higher"],
                        rules_insufficient=rc["insufficient"],
                        itemset_or_median=float(items.or_mh.median()),
                        itemset_crude_or_median=float(items.crude_or.median()),
                    )
                )
    out = OUT / "diagnostics"
    out.mkdir(exist_ok=True)
    frame = pd.DataFrame(rows)
    frame.to_csv(out / "invoice_frequency_diagnostic.csv", index=False)
    return frame


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    checks = []

    def check(name, ok, rows=0, method=""):
        checks.append(dict(check=name, passed=bool(ok), rows=int(rows), method=method))
        pd.DataFrame(checks).to_csv(OUT / "audit_checks.csv", index=False)
        print(("PASS " if ok else "FAIL ") + name, rows, flush=True)

    input_hashes = {p.as_posix(): sha(p) for p in SOURCE.rglob("*") if p.is_file()}
    raw = Path("data/raw/Online_Retail.csv")
    data_config = json.loads((SOURCE / "data_profile.json").read_text())
    check("raw_hash", sha(raw) == data_config["input_sha256"], method="SHA-256")
    clean, audit, _ = clean_transactions(load_raw(raw, data_config["encoding"]))
    validate_clean(clean)
    clean_path = LOCAL / "cleaned_transactions.csv"
    clean.to_csv(clean_path, index=False, date_format="%Y-%m-%d %H:%M:%S")
    audit.to_csv(OUT / "cleaning_audit.csv", index=False)
    rfm, _ = build_rfm(clean)
    rfm_path = LOCAL / "customer_rfm.csv"
    rfm.to_csv(rfm_path, index=False)
    tables, _ = prepare_features(rfm)
    with threadpool_limits(limits=1):
        assignments = []
        for algorithm in ["kmeans", "agglomerative"]:
            labels, _ = fit_model(
                tables["log1p_standardized"][FEATURES].to_numpy(float), algorithm, 2
            )
            part = rfm[["CustomerID"]].assign(cluster=labels)
            cid = f"log1p_standardized_{algorithm}_k2"
            assignments.append(part.assign(config_id=cid))
            d = OUT / "contrast_robustness" / cid
            d.mkdir(parents=True, exist_ok=True)
            # Individual labels remain under data/, never in published results.
            lp = LOCAL / cid
            lp.mkdir(exist_ok=True)
            part.to_csv(lp / "segments.csv", index=False)
        segments = assignments[0][["CustomerID", "cluster"]]
    seg_path = LOCAL / "customer_segments.csv"
    segments.to_csv(seg_path, index=False)
    catalog = set(clean.StockCode)
    baskets = make_baskets(clean)
    groups, coverage = segmented_baskets(clean, segments)
    names = name_segments(segments, rfm)
    pops = {"all": baskets.tolist()}
    for label, items in groups.items():
        pops[names[int(label)]] = items
    owner = clean.dropna(subset=["CustomerID"])[["InvoiceNo", "CustomerID"]].drop_duplicates()
    pops["known_id"] = baskets.loc[owner.InvoiceNo].tolist()
    (OUT / "coverage.json").write_text(json.dumps(coverage, indent=2))
    db = TransactionDB.from_dataframe(clean)
    dbs = segment_databases(db, segments, names)
    check(
        "basket_population",
        db.n == len(baskets) and all(db.n == 19773 for _ in [0]),
        len(baskets),
        "groupby InvoiceNo, distinct StockCode",
    )
    check("invoice_single_owner", clean.groupby("InvoiceNo").CustomerID.nunique().le(1).all())

    def recount(source, population, label):
        frame = normal_rules(source, catalog)
        actual = score_rules(
            frame[["antecedents", "consequents", "support", "confidence", "lift"]], population
        )
        ok = actual.filter(like="_matches").all().all()
        ok = ok and np.array_equal(actual.joint_count.to_numpy(), frame["count"].to_numpy())
        if "n_baskets" in frame:
            ok = ok and frame.n_baskets.eq(len(population)).all()
        check(label, ok, len(frame), "independent invoice-set intersections")
        return actual

    def recount_itemsets(source, population, label):
        inverted_codes = {}
        for i, basket in enumerate(population):
            for code in basket:
                inverted_codes.setdefault(code, set()).add(i)
        seen, ok = set(), True
        for row in source.itertuples():
            tokens = str(row.itemset).split()
            key = frozenset(tokens)
            if not key or len(key) != len(tokens) or key in seen or not key <= catalog:
                raise ValueError("Invalid or duplicate itemset export")
            seen.add(key)
            count = len(set.intersection(*(inverted_codes.get(c, set()) for c in key)))
            ok = ok and count == row.count and row.n_baskets == len(population)
            ok = (
                ok
                and len(key) == row.length
                and np.isclose(row.support, count / len(population), rtol=1e-6, atol=1e-8)
            )
        check(label, ok, len(source), "all exported itemsets, independent set intersections")

    recount_itemsets(
        pd.read_csv(SOURCE / "association/frequent_itemsets_reference.csv", dtype={"itemset": str}),
        pops["all"],
        "reference_itemset_export",
    )
    for group, pop in pops.items():
        recount_itemsets(
            pd.read_csv(
                SOURCE / f"cluster_association/itemsets_relative_{group}.csv",
                dtype={"itemset": str},
            ),
            pop,
            f"itemset_export_{group}",
        )

    global_rules = pd.read_csv(
        SOURCE / "association/association_rules_reference.csv",
        dtype={"antecedent": str, "consequent": str},
    )
    recount(global_rules, pops["all"], "global_rules_recount").to_csv(
        OUT / "global_rules_recount.csv", index=False
    )
    all_rules = {}
    for mode in ["relative", "absolute"]:
        frame = pd.read_csv(
            SOURCE / f"cluster_association/rules_{mode}.csv",
            dtype={"antecedent": str, "consequent": str},
        )
        all_rules[mode] = frame
        for group, part in frame.groupby("group"):
            recount(part.reset_index(drop=True), pops[group], f"{mode}_{group}_recount")
    union = pd.concat(
        [
            normal_rules(f, catalog)[["antecedents", "consequents"]]
            for f in [global_rules, all_rules["relative"]]
        ]
    )
    union = union.drop_duplicates().reset_index(drop=True)
    union_scores = []
    for group, pop in pops.items():
        union_scores.append(score_rules(union, pop).assign(group=group))
    pd.concat(union_scores, ignore_index=True).to_csv(
        OUT / "rules_union_all_scopes.csv", index=False
    )

    # Re-run both implementations at every support; classic is checked at the
    # reference support. Timing is a new measurement, not the original benchmark.
    saved_bench = pd.read_csv(SOURCE / "association/benchmark.csv")
    new_bench, found = [], {}
    inverted = {}
    for i, basket in enumerate(db.baskets):
        for item in basket:
            inverted.setdefault(item, set()).add(i)
    for support in SUPPORTS:
        per_algorithm = {}
        for name, fn in [("Apriori (bitmap)", apriori), ("FP-Growth", fpgrowth)]:
            times = []
            for repeat in range(3 if support == 0.01 else 1):
                db.clear_cache()
                start = perf_counter()
                counts = fn(db, support)
                times.append(perf_counter() - start)
            per_algorithm[name] = counts
            expected = saved_bench[
                (saved_bench.algorithm == name) & (saved_bench.min_support == support)
            ].iloc[0]
            check(
                f"{name}_support_{support}_count",
                len(counts) == expected.itemsets,
                len(counts),
                "full rerun, no max_len",
            )
            new_bench.append(
                dict(
                    algorithm=name,
                    min_support=support,
                    itemsets=len(counts),
                    repeats=len(times),
                    median_seconds=float(np.median(times)),
                    iqr_seconds=float(np.percentile(times, 75) - np.percentile(times, 25)),
                    timings=json.dumps(times),
                )
            )
        a, b = per_algorithm.values()
        check(f"algorithms_exact_{support}", a == b, len(a), "all itemsets and integer counts")
        ok = all(
            len(set.intersection(*(inverted[i] for i in key))) == count for key, count in b.items()
        )
        check(
            f"independent_itemset_recount_{support}",
            ok,
            len(b),
            "Python set intersections, all discovered itemsets",
        )
        found[support] = b
        pd.DataFrame(new_bench).to_csv(OUT / "benchmark_recomputed.csv", index=False)
    db.clear_cache()
    start = perf_counter()
    classic = apriori_classic(db, 0.01, max_seconds=300)
    check(
        "classic_reference_exact",
        classic == found[0.01],
        len(classic),
        "full classic Apriori at support 1%",
    )
    (OUT / "classic_reference_timing.json").write_text(
        json.dumps({"repeats": 1, "seconds": perf_counter() - start})
    )
    counts_table = rule_count_table(db, found, CONFIDENCES)
    counts_table.to_csv(OUT / "rule_counts_recomputed.csv", index=False)
    check(
        "rule_threshold_grid",
        compare_frames(
            counts_table,
            pd.read_csv(SOURCE / "association/rule_counts.csv"),
            ["min_support", "min_confidence"],
        ),
        len(counts_table),
    )
    ref = decode_rules(generate_rules(found[0.01], db, 0.5, max_consequent_len=1, min_lift=1.0), db)
    check(
        "reference_rule_keys_and_metrics",
        compare_frames(ref, global_rules, ["antecedent", "consequent"]),
        len(ref),
    )
    cs, _ = robustness.rule_customer_support(
        db, generate_rules(found[0.01], db, 0.5, max_consequent_len=1, min_lift=1.0)
    )
    check(
        "customer_support_reproduction",
        compare_frames(
            cs,
            pd.read_csv(
                SOURCE / "association/rules_customer_support.csv",
                dtype={"antecedent": str, "consequent": str},
            ),
            ["antecedent", "consequent"],
        ),
        len(cs),
    )
    temporal, temporal_summary = robustness.temporal_stability(db)
    temporal.to_csv(OUT / "temporal_recomputed.csv", index=False)
    (OUT / "temporal_summary.json").write_text(json.dumps(temporal_summary, indent=2))
    check(
        "temporal_holdout_reproduction",
        compare_frames(
            temporal,
            pd.read_csv(
                SOURCE / "association/rules_temporal_holdout.csv",
                dtype={"antecedent": str, "consequent": str},
            ),
            ["antecedent", "consequent"],
        ),
        len(temporal),
    )
    early, late = robustness.temporal_halves(db)
    for prefix, period in [("train", early), ("test", late)]:
        source = temporal.rename(
            columns={f"{prefix}_" + c: c for c in ["count", "support", "confidence", "lift"]}
        )
        source = source[["antecedent", "consequent", "count", "support", "confidence", "lift"]]
        population = [frozenset(period.items[i] for i in b) for b in period.baskets]
        recount(source, population, f"temporal_{prefix}_independent_recount")

    reproduction = OUT / "cluster_association"
    cluster_arm.run(clean_path, seg_path, rfm_path, out=reproduction)
    for name, keys in [
        ("rules_relative.csv", ["group", "antecedent", "consequent"]),
        ("rules_absolute.csv", ["group", "antecedent", "consequent"]),
        ("group_summary.csv", ["group"]),
        ("rule_comparison.csv", ["antecedent", "consequent"]),
        ("overlap.csv", ["mode", "left", "right", "kind"]),
        ("random_baseline.csv", ["seed"]),
    ]:
        a = pd.read_csv(reproduction / name, dtype={"antecedent": str, "consequent": str})
        b = pd.read_csv(
            SOURCE / "cluster_association" / name, dtype={"antecedent": str, "consequent": str}
        )
        check(
            "integrated_" + name,
            compare_frames(a, b, keys),
            len(a),
            "team pipeline rerun with original parameters",
        )
    for algorithm in ["kmeans", "agglomerative"]:
        cid = f"log1p_standardized_{algorithm}_k2"
        dest = OUT / "contrast_robustness" / cid
        cluster_contrast.run(
            clean_path, LOCAL / cid / "segments.csv", rfm_path, out=dest, compare_old=False
        )
        for filename, keys in [
            ("itemset_contrast.csv", ["itemset"]),
            ("rule_contrast.csv", ["antecedent", "consequent"]),
            ("itemset_contrast_exposure.csv", ["itemset"]),
            ("rule_contrast_exposure.csv", ["antecedent", "consequent"]),
            ("sensitivity.csv", ["support", "strata_requested", "exposure_adjusted"]),
        ]:
            a = pd.read_csv(
                dest / filename, dtype={"itemset": str, "antecedent": str, "consequent": str}
            )
            b = pd.read_csv(
                SOURCE / "cluster_robustness" / cid / filename,
                dtype={"itemset": str, "antecedent": str, "consequent": str},
            )
            check(cid + "_" + filename, compare_frames(a, b, keys), len(a))
    # Preserve only source label hashes in the deliverable, not customer IDs.
    reference_path = Path("results/evaluation/source_segment_hashes.json")
    reference = json.loads(reference_path.read_text()) if reference_path.exists() else {}
    for algorithm in ["kmeans", "agglomerative"]:
        cid = f"log1p_standardized_{algorithm}_k2"
        source_file = SOURCE / "cluster_robustness" / cid / "segments.csv"
        if source_file.exists():
            reference[cid] = segment_digest(source_file)
        check(
            cid + "_source_segment_match",
            segment_digest(LOCAL / cid / "segments.csv") == reference.get(cid),
            len(rfm),
            "SHA-256 of sorted labels with normalized newlines",
        )
    reference_path.write_text(json.dumps(reference, indent=2))
    diag = frequency_diagnostic(db, rfm)
    check(
        "frequency_diagnostics",
        compare_frames(
            diag,
            pd.read_csv(SOURCE / "cluster_diagnostics/invoice_frequency_diagnostic.csv"),
            ["config_id", "strata", "exposure_adjusted"],
        ),
        len(diag),
    )
    unchanged = all(sha(p) == digest for p, digest in input_hashes.items())
    check("source_metrics_unchanged", unchanged, len(input_hashes), "SHA-256 before/after")
    saved_clean_hash = json.loads((SOURCE / "association/association_summary.json").read_text())[
        "input_sha256"
    ]
    status = dict(
        status="passed" if all(x["passed"] for x in checks) else "mismatch",
        checks=len(checks),
        checks_passed=sum(x["passed"] for x in checks),
        raw_sha256=sha(raw),
        clean_rows=len(clean),
        baskets=db.n,
        customers=len(rfm),
        item_codes=len(db.items),
        union_rules=len(union),
        clean_file_sha256=sha(clean_path),
        upstream_clean_file_sha256=saved_clean_hash,
        clean_bytes_match_upstream=sha(clean_path) == saved_clean_hash,
        versions=dict(
            python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__
        ),
        source_hashes=input_hashes,
        limitations=[
            "Original timing samples and full-process memory cannot be reconstructed from aggregate exports.",
            "Inferential pipelines are reproduced with team code; this is not independent statistical validation.",
            "No recommendation Precision@K/Recall@K or business intervention test.",
        ],
    )
    (OUT / "status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(
        json.dumps({k: v for k, v in status.items() if k != "source_hashes"}, indent=2), flush=True
    )
    if status["status"] != "passed":
        raise RuntimeError("Audit differences found; see audit_checks.csv")
    return status


if __name__ == "__main__":
    run()
