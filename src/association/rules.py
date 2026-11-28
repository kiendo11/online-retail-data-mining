from itertools import combinations
import numpy as np
import pandas as pd

RULE_COLUMNS = [
    "antecedent",
    "consequent",
    "count",
    "support",
    "confidence",
    "lift",
    "leverage",
    "conviction",
    "antecedent_support",
    "consequent_support",
    "n_baskets",
]


def itemsets_frame(counts, db):
    rows = [
        dict(
            itemset=" ".join(db.decode(k)),
            length=len(k),
            count=c,
            support=c / db.n,
            n_baskets=db.n,
            description=db.label(k),
        )
        for k, c in counts.items()
    ]
    return pd.DataFrame(
        rows, columns=["itemset", "length", "count", "support", "n_baskets", "description"]
    ).sort_values(["length", "count", "itemset"], ascending=[True, False, True], ignore_index=True)


def generate_rules(counts, db, min_confidence, max_consequent_len=1, min_lift=None):
    """Rules A => B from frequent itemsets; A and B are looked up in `counts` (downward closure), no rescan.

    max_consequent_len=1 keeps rules to one consequent item; None enumerates every split.
    """
    n, rows = db.n, []
    for itemset, count in counts.items():
        k = len(itemset)
        if k < 2:
            continue
        support = count / n
        top = k - 1 if max_consequent_len is None else min(k - 1, max_consequent_len)
        for r in range(1, top + 1):
            for cons in combinations(itemset, r):
                ant = tuple(i for i in itemset if i not in cons)
                ant_s, cons_s = counts[ant] / n, counts[cons] / n
                conf = support / ant_s
                if conf < min_confidence:
                    continue
                lift = conf / cons_s
                if min_lift is not None and lift < min_lift:
                    continue
                conv = np.inf if conf >= 1 else (1 - cons_s) / (1 - conf)
                rows.append(
                    (
                        ant,
                        cons,
                        count,
                        support,
                        conf,
                        lift,
                        support - ant_s * cons_s,
                        conv,
                        ant_s,
                        cons_s,
                        n,
                    )
                )
    return pd.DataFrame(rows, columns=RULE_COLUMNS).sort_values(
        ["lift", "confidence", "count"], ascending=False, ignore_index=True
    )


def decode_rules(rules, db):
    out = rules.copy()
    out["antecedent_desc"] = [db.label(a) for a in rules.antecedent]
    out["consequent_desc"] = [db.label(c) for c in rules.consequent]
    out["antecedent"] = [" ".join(db.decode(a)) for a in rules.antecedent]
    out["consequent"] = [" ".join(db.decode(c)) for c in rules.consequent]
    return out
