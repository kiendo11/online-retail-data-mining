from itertools import combinations
from math import comb
from time import perf_counter


def apriori(db, min_support, max_len=None):
    """Level-wise Apriori with join + prune; support counted by AND-ing item bitmaps.

    Returns {sorted tuple of item ids: absolute count} for every itemset with count >= ceil(min_support * n).
    """
    min_count = db.min_count(min_support)
    bits = db.bitmaps()
    level = {(i,): bits[i] for i in range(len(bits)) if db.item_counts[i] >= min_count}
    result = {k: int(db.item_counts[k[0]]) for k in level}
    size = 1
    while level and (max_len is None or size < max_len):
        groups = {}
        for itemset in level:
            groups.setdefault(itemset[:-1], []).append(itemset)
        nxt = {}
        for members in groups.values():
            for a, b in combinations(members, 2):
                cand = a + (b[-1],)
                if size > 1 and any(
                    sub not in level for sub in combinations(cand, size) if sub != a and sub != b
                ):
                    continue
                bm = level[a] & level[b]
                count = bm.bit_count()
                if count >= min_count:
                    nxt[cand] = bm
        result.update({k: v.bit_count() for k, v in nxt.items()})
        level, size = nxt, size + 1
    return result


class TimeBudgetExceeded(Exception):
    pass


def _candidates(frequent, size):
    """Join frequent size-itemsets sharing a (size-1)-prefix, then prune candidates with an infrequent subset."""
    groups, known = {}, set(frequent)
    for itemset in frequent:
        groups.setdefault(itemset[:-1], []).append(itemset)
    out = []
    for members in groups.values():
        for a, b in combinations(members, 2):
            cand = a + (b[-1],)
            if size == 1 or all(
                sub in known for sub in combinations(cand, size) if sub != a and sub != b
            ):
                out.append(cand)
    return out


def apriori_classic(db, min_support, max_len=None, max_seconds=None):
    """Textbook Apriori: candidates are counted by scanning every basket (horizontal layout), no bitmaps.

    Per basket, either the basket's size-k subsets are looked up in the candidate set or each candidate is tested,
    whichever is cheaper. Raises TimeBudgetExceeded when max_seconds elapses.
    """
    start = perf_counter()
    min_count = db.min_count(min_support)
    frequent = {(i,) for i in range(len(db.items)) if db.item_counts[i] >= min_count}
    result = {k: int(db.item_counts[k[0]]) for k in frequent}
    size = 1
    while frequent and (max_len is None or size < max_len):
        size += 1
        cands = _candidates(sorted(frequent), size - 1)
        if not cands:
            break
        cand_set, counts = set(cands), dict.fromkeys(cands, 0)
        useful = {i for c in cands for i in c}
        for t, basket in enumerate(db.baskets):
            if max_seconds is not None and t % 256 == 0 and perf_counter() - start > max_seconds:
                raise TimeBudgetExceeded(f"size {size} after {perf_counter() - start:.0f}s")
            items = sorted(basket & useful)
            if len(items) < size:
                continue
            if comb(len(items), size) <= len(cands):
                for sub in combinations(items, size):
                    if sub in cand_set:
                        counts[sub] += 1
            else:
                bset = set(items)
                for c in cands:
                    if bset.issuperset(c):
                        counts[c] += 1
        frequent = {c for c, n in counts.items() if n >= min_count}
        result.update({c: counts[c] for c in frequent})
    return result
