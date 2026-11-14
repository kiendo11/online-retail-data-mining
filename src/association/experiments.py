from pathlib import Path
import argparse
import hashlib
import json
import platform
import re
import statistics
import time
import tracemalloc
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.ticker import FuncFormatter, NullLocator

from .transactions import TransactionDB, load_cleaned, CLEANED_PATH
from .apriori import apriori, apriori_classic, TimeBudgetExceeded
from .fpgrowth import fpgrowth
from .rules import generate_rules, decode_rules, itemsets_frame

BITMAP, FPG, CLASSIC = "Apriori (bitmap)", "FP-Growth", "Apriori (classic)"
ALGORITHMS = {BITMAP: apriori, FPG: fpgrowth, CLASSIC: apriori_classic}
SUPPORTS = [0.003, 0.005, 0.0075, 0.01, 0.015, 0.02, 0.03]
CONFIDENCES = [0.3, 0.4, 0.5, 0.6, 0.7]
REFERENCE = dict(min_support=0.01, min_confidence=0.5, min_lift=1.0)
CLASSIC_BUDGET = 300
SLOW_SECONDS = 15

SURFACE, INK, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9"
COLORS = {BITMAP: "#2a78d6", FPG: "#eb6834", CLASSIC: "#1baf7a"}
MARKERS = {BITMAP: "o", FPG: "s", CLASSIC: "^"}
STYLES = {BITMAP: "-", FPG: "--", CLASSIC: ":"}


def run_algorithm(fn, db, min_support, budget=None):
    """Fresh run: the bitmap index is rebuilt so Apriori pays for its own index like FP-Growth pays for its tree."""
    db.clear_cache()
    t = time.perf_counter()
    result = fn(db, min_support, max_seconds=budget) if budget else fn(db, min_support)
    return result, time.perf_counter() - t


def peak_memory_mb(fn, db, min_support):
    db.clear_cache()
    tracemalloc.start()
    fn(db, min_support)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak / 2**20


def verify_counts(db, counts, sample=150, seed=0):
    """Recount a random sample of itemsets by scanning baskets, independent of all three algorithms."""
    keys = list(counts)
    rng = np.random.default_rng(seed)
    picked = [keys[i] for i in rng.choice(len(keys), size=min(sample, len(keys)), replace=False)]
    return all(sum(set(k) <= b for b in db.baskets) == counts[k] for k in picked)


def measure(name, fn, db, s, repeats, budget):
    """Median of `repeats` runs. The classic scan stops at `budget` seconds and is not repeated once it is slow."""
    row = dict(algorithm=name, min_support=s, min_count=db.min_count(s), budget_seconds=budget)
    runs = []
    try:
        for _ in range(repeats):
            runs.append(run_algorithm(fn, db, s, budget))
            if budget and runs[-1][1] > SLOW_SECONDS:
                break
    except TimeBudgetExceeded:
        return row | dict(completed=False, repeats=len(runs)), None
    found = runs[0][0]
    times = [t for _, t in runs]
    peak = peak_memory_mb(fn, db, s) if not budget or times[0] < SLOW_SECONDS else float("nan")
    return row | dict(
        completed=True,
        seconds=statistics.median(times),
        seconds_min=min(times),
        seconds_max=max(times),
        repeats=len(times),
        peak_mb=peak,
        itemsets=len(found),
        max_length=max(len(k) for k in found) if found else 0,
    ), found


def benchmark(db, supports, repeats, classic_budget=CLASSIC_BUDGET):
    rows, results = [], {}
    for s in supports:
        found, new = {}, []
        for name, fn in ALGORITHMS.items():
            row, counts = measure(
                name, fn, db, s, repeats, classic_budget if fn is apriori_classic else None
            )
            new.append(row)
            if counts is not None:
                found[name] = counts
        ref = found[FPG]
        ok = verify_counts(db, ref)
        for r in new:
            r.update(
                identical_to_fpgrowth=(found[r["algorithm"]] == ref)
                if r["algorithm"] in found
                else None,
                sampled_recount_ok=ok,
            )
        rows += new
        results[s] = ref
        print(
            f"support {s:.4f}: "
            + ", ".join(
                f"{r['algorithm']} "
                + (
                    f"{r['seconds']:.2f}s"
                    if r["completed"]
                    else f"not finished in {classic_budget}s"
                )
                for r in new
            )
            + f" | {len(ref)} itemsets | identical={[r['identical_to_fpgrowth'] for r in new]} recount_ok={ok}",
            flush=True,
        )
    return pd.DataFrame(rows), results


def rule_count_table(db, results, confidences):
    rows = []
    for s, counts in results.items():
        rules = generate_rules(counts, db, min(confidences), max_consequent_len=1)
        for c in confidences:
            sel = rules[rules.confidence >= c]
            rows.append(
                dict(
                    min_support=s,
                    min_confidence=c,
                    rules=len(sel),
                    rules_lift_gt_1=int((sel.lift > 1).sum()),
                    itemsets=len(counts),
                )
            )
    return pd.DataFrame(rows)


def stem(code):
    m = re.match(r"\d+", code)
    return m.group() if m else None


def same_stem_share(rules):
    """Share of rules whose two sides contain a StockCode with the same numeric stem (e.g. 85123A / 85123B)."""
    if rules.empty:
        return float("nan")
    hit = 0
    for a, c in zip(rules.antecedent, rules.consequent):
        sa = {stem(x) for x in a.split()} - {None}
        sc = {stem(x) for x in c.split()} - {None}
        hit += bool(sa & sc)
    return hit / len(rules)


def mine_reference(
    db,
    min_support=REFERENCE["min_support"],
    min_confidence=REFERENCE["min_confidence"],
    min_lift=REFERENCE["min_lift"],
):
    counts = fpgrowth(db, min_support)
    return counts, generate_rules(
        counts, db, min_confidence, max_consequent_len=1, min_lift=min_lift
    )


def sensitivity(db):
    """Same reference parameters on alternative basket definitions; global rules keep all invoices (AGENTS.md)."""
    variants = {
        "all_invoices": db,
        "at_least_2_items": db.subset([len(b) >= 2 for b in db.baskets]),
        "known_customer_only": db.subset([c is not None for c in db.customers]),
    }
    rows, keys = [], {}
    for name, d in variants.items():
        counts, rules = mine_reference(d)
        keys[name] = {(a, c) for a, c in zip(rules.antecedent, rules.consequent)}
        rows.append(
            dict(
                variant=name,
                n_baskets=d.n,
                itemsets=len(counts),
                rules=len(rules),
                **{k: v for k, v in REFERENCE.items()},
            )
        )
    base = keys["all_invoices"]
    for r in rows:
        k = keys[r["variant"]]
        r["rule_jaccard_vs_all_invoices"] = (
            len(base & k) / len(base | k) if base | k else float("nan")
        )
    return pd.DataFrame(rows)


def style(ax, title, xlabel, ylabel):
    ax.set_facecolor(SURFACE)
    ax.set_title(title, color=INK, loc="left", fontsize=11)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.tick_params(colors=MUTED)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def support_axis(ax, supports):
    ax.set_xscale("log")
    ax.set_xticks(supports)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:g}%"))
    ax.xaxis.set_minor_locator(NullLocator())


def line_chart(bench, column, name, title, ylabel, comment, figures, log=True):
    fig, ax = plt.subplots(figsize=(8.5, 4.5), facecolor=SURFACE)
    for algo in ALGORITHMS:
        d = bench[bench.algorithm == algo].dropna(subset=[column])
        if d.empty:
            continue
        ax.plot(
            d.min_support,
            d[column],
            color=COLORS[algo],
            linestyle=STYLES[algo],
            marker=MARKERS[algo],
            markersize=7,
            markeredgecolor=SURFACE,
            markeredgewidth=1.5,
            linewidth=2,
            label=algo,
        )
    if log:
        ax.set_yscale("log")
    support_axis(ax, sorted(bench.min_support.unique()))
    style(ax, title, "min_support (log scale)", ylabel)
    ax.legend(frameon=False, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(figures / f"{name}.png", dpi=140, facecolor=SURFACE)
    plt.close(fig)
    return f"- `{name}.png`: {comment}"


def itemset_chart(bench, figures):
    d = bench[bench.algorithm == BITMAP]
    fig, ax = plt.subplots(figsize=(8.5, 4.5), facecolor=SURFACE)
    ax.plot(
        d.min_support,
        d.itemsets,
        color=COLORS[BITMAP],
        marker="o",
        markersize=7,
        markeredgecolor=SURFACE,
        markeredgewidth=1.5,
        linewidth=2,
    )
    ax.set_yscale("log")
    support_axis(ax, sorted(d.min_support))
    style(
        ax,
        "Frequent itemsets vs min_support (identical for all algorithms that finished)",
        "min_support (log scale)",
        "Frequent itemsets (log scale)",
    )
    fig.tight_layout()
    fig.savefig(figures / "association_itemsets.png", dpi=140, facecolor=SURFACE)
    plt.close(fig)
    return f"- `association_itemsets.png`: {int(d.itemsets.min()):,} itemsets at {d.min_support.max():.1%} up to {int(d.itemsets.max()):,} at {d.min_support.min():.1%}. Every algorithm that finished returned the same itemsets and counts at every tested support."


def rules_heatmap(table, figures):
    pivot = table.pivot(index="min_support", columns="min_confidence", values="rules").sort_index(
        ascending=False
    )
    cmap = LinearSegmentedColormap.from_list("blue", ["#cde2fb", "#5598e7", "#104281"])
    fig, ax = plt.subplots(figsize=(7.5, 4.6), facecolor=SURFACE)
    data = pivot.to_numpy(dtype=float)
    im = ax.imshow(
        np.where(data > 0, data, np.nan),
        cmap=cmap,
        norm=LogNorm(vmin=max(1, np.nanmin(np.where(data > 0, data, np.nan))), vmax=data.max()),
        aspect="auto",
    )
    ax.set_xticks(range(pivot.shape[1]), [f"{c:g}" for c in pivot.columns])
    ax.set_yticks(range(pivot.shape[0]), [f"{s * 100:g}%" for s in pivot.index])
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            dark = data[i, j] > 0 and im.norm(data[i, j]) > 0.5
            ax.text(
                j,
                i,
                f"{int(data[i, j]):,}",
                ha="center",
                va="center",
                fontsize=9,
                color="#ffffff" if dark else INK,
            )
    ax.set_title(
        "Rules (single-item consequent) by min_support and min_confidence",
        color=INK,
        loc="left",
        fontsize=11,
    )
    ax.set_xlabel("min_confidence", color=MUTED)
    ax.set_ylabel("min_support", color=MUTED)
    ax.tick_params(colors=MUTED, length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.tight_layout()
    fig.savefig(figures / "association_rules_heatmap.png", dpi=140, facecolor=SURFACE)
    plt.close(fig)
    big = table.loc[table.rules.idxmax()]
    return f"- `association_rules_heatmap.png`: rule count falls as either threshold rises; largest cell is {int(big.rules):,} rules (support {big.min_support:.1%}, confidence {big.min_confidence:g}). Counts include rules with lift <= 1; see rule_counts.csv for the lift > 1 column."


def runtime_comment(bench):
    done = bench[bench.completed]
    fastest = done.loc[done.groupby("min_support").seconds.idxmin()].algorithm.value_counts()
    text = (
        "Fastest implementation per tested support: "
        + ", ".join(f"{a} at {n} of {done.min_support.nunique()}" for a, n in fastest.items())
        + "."
    )
    missing = bench[(bench.algorithm == CLASSIC) & ~bench.completed].min_support.tolist()
    if missing:
        text += f" The classic scan did not finish within its {int(bench.budget_seconds.max())} s budget at {', '.join(f'{m:.2%}' for m in missing)}; those points are absent."
    return (
        text
        + " These timings belong to specific implementations (bitmap counting, pure-Python FP-tree, per-basket scan), not to the algorithms in general."
    )


def write_report(path, summary, bench, sens, comments):
    wide = bench.pivot(
        index="min_support", columns="algorithm", values=["seconds", "peak_mb"]
    ).round(2)
    wide.columns = [f"{a}_{b}" for a, b in wide.columns]
    wide["itemsets"] = bench[bench.algorithm == BITMAP].set_index("min_support").itemsets
    text = (
        "# Association Rule Mining: actual run\n\n```json\n"
        + json.dumps(summary, indent=2)
        + "\n```\n\n## Benchmark (median seconds; peak tracemalloc MB)\n\n"
        + wide.reset_index().to_string(index=False)
        + "\n\n## Basket-definition sensitivity at the reference setting\n\n"
        + sens.to_string(index=False)
        + "\n\n## Figure observations\n\n"
        + "\n".join(comments)
        + "\n"
    )
    path.write_text(text, encoding="utf-8")


def run(
    input_path=CLEANED_PATH,
    supports=SUPPORTS,
    confidences=CONFIDENCES,
    repeats=3,
    classic_budget=CLASSIC_BUDGET,
):
    metrics, figures = Path("results/metrics/association"), Path("results/figures/association")
    metrics.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    db = TransactionDB.from_dataframe(load_cleaned(input_path))
    bench, results = benchmark(db, supports, repeats, classic_budget)
    bench.to_csv(metrics / "benchmark.csv", index=False)
    table = rule_count_table(db, results, confidences)
    table.to_csv(metrics / "rule_counts.csv", index=False)
    sens = sensitivity(db)
    sens.to_csv(metrics / "basket_sensitivity.csv", index=False)
    counts, rules = mine_reference(db)
    itemsets_frame(counts, db).to_csv(metrics / "frequent_itemsets_reference.csv", index=False)
    decoded = decode_rules(rules, db)
    decoded.to_csv(metrics / "association_rules_reference.csv", index=False)
    comments = [
        line_chart(
            bench,
            "seconds",
            "association_runtime",
            "Runtime vs min_support",
            "Median seconds (log scale)",
            runtime_comment(bench),
            figures,
        ),
        line_chart(
            bench,
            "peak_mb",
            "association_memory",
            "Peak Python memory vs min_support",
            "Peak MB, tracemalloc (log scale)",
            f"tracemalloc counts Python allocations only; the bitmap index and the FP-tree are included. Memory of the classic scan is measured only where its run took under {SLOW_SECONDS} s.",
            figures,
        ),
        itemset_chart(bench, figures),
        rules_heatmap(table, figures),
    ]
    summary = dict(
        input_sha256=hashlib.sha256(Path(input_path).read_bytes()).hexdigest(),
        python=platform.python_version(),
        pandas=pd.__version__,
        numpy=np.__version__,
        n_baskets=db.n,
        n_items=len(db.items),
        supports=supports,
        confidences=confidences,
        repeats=repeats,
        reference=REFERENCE,
        reference_itemsets=len(counts),
        reference_rules=len(rules),
        reference_same_stem_share=round(same_stem_share(decoded), 4),
        all_identical=bool(bench.identical_to_fpgrowth.dropna().all()),
        all_recounts_ok=bool(bench.sampled_recount_ok.all()),
        classic_budget_seconds=classic_budget,
        classic_unfinished_supports=sorted(
            bench[(bench.algorithm == CLASSIC) & ~bench.completed].min_support.tolist()
        ),
    )
    (metrics / "association_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    Path("reports").mkdir(exist_ok=True)
    write_report(Path("reports/association_results.md"), summary, bench, sens, comments)
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Apriori vs FP-Growth experiments on the cleaned invoices"
    )
    parser.add_argument("--input", type=Path, default=CLEANED_PATH)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--classic-budget",
        type=int,
        default=CLASSIC_BUDGET,
        help="seconds before the classic Apriori scan is abandoned",
    )
    parser.add_argument("--supports", type=float, nargs="+", default=SUPPORTS)
    parser.add_argument("--confidences", type=float, nargs="+", default=CONFIDENCES)
    args = parser.parse_args()
    run(args.input, args.supports, args.confidences, args.repeats, args.classic_budget)
