"""Attach customer clusters (from the clustering step) to invoice baskets.

Only the file `data/processed/customer_segments.csv` (CustomerID, cluster) is consumed; no clustering code is imported.
Cluster ids are arbitrary labels, so groups are named from their own RFM profile instead of the number.
"""

from pathlib import Path
import numpy as np
import pandas as pd

SEGMENTS_PATH = Path("data/processed/customer_segments.csv")
RFM_PATH = Path("data/processed/customer_rfm.csv")

ALL, KNOWN = "all", "known_id"
ENGAGED, OCCASIONAL = "engaged", "occasional"
SEGMENT_NAMES = (ENGAGED, OCCASIONAL)


def load_segments(path=SEGMENTS_PATH):
    """Read CustomerID/cluster with CustomerID as string and reject malformed hand-offs."""
    seg = pd.read_csv(path, dtype={"CustomerID": "string"})
    if list(seg.columns) != ["CustomerID", "cluster"]:
        raise ValueError(f"Unexpected columns in {path}: {list(seg.columns)}")
    if seg.isna().any().any() or seg.CustomerID.duplicated().any():
        raise ValueError("Segments contain missing values or duplicate CustomerID")
    if not set(seg.cluster) <= {0, 1} or seg.cluster.nunique() != 2:
        raise ValueError(f"Expected exactly the labels 0 and 1, got {sorted(set(seg.cluster))}")
    return seg


def name_segments(segments, rfm):
    """Map cluster id -> name by RFM medians: the recent AND more frequent cluster is 'engaged'.

    Raises when the two criteria disagree, so a relabelled or different clustering cannot be silently misnamed.
    """
    merged = rfm.merge(segments, on="CustomerID", validate="one_to_one")
    if len(merged) != len(segments):
        raise ValueError("Segments and RFM do not cover the same customers")
    med = merged.groupby("cluster")[["Recency", "Frequency", "Monetary"]].median()
    recent = med.Recency.idxmin()
    frequent = med.Frequency.idxmax()
    if recent != frequent:
        raise ValueError(f"Ambiguous segment profile:\n{med}")
    other = 1 - recent
    return {int(recent): ENGAGED, int(other): OCCASIONAL}


def segment_profile(segments, rfm, names):
    """Customers, share and RFM mean/median per named segment (used as table in the report)."""
    merged = rfm.merge(segments, on="CustomerID", validate="one_to_one")
    merged["segment"] = merged.cluster.map(names)
    g = merged.groupby("segment")
    prof = g[["Recency", "Frequency", "Monetary"]].agg(["mean", "median"])
    prof.columns = [f"{a}_{b}" for a, b in prof.columns]
    prof.insert(0, "customers", g.size())
    prof.insert(1, "customer_share", g.size() / len(merged))
    prof["monetary_share"] = g.Monetary.sum() / merged.Monetary.sum()
    prof.insert(0, "original_cluster", merged.groupby("segment").cluster.first())
    return prof.reindex(list(SEGMENT_NAMES)).reset_index()


def segment_databases(db, segments, names):
    """Split a TransactionDB into {all, known_id, engaged, occasional}.

    Join is by CustomerID (many invoices -> one customer), never by row order. Invoices without CustomerID
    have no label and appear only in `all`. Item ids are shared by every database, so rules compare by id.
    """
    label = dict(zip(segments.CustomerID.astype(str), segments.cluster))
    ids = db.customers
    known = np.array([c is not None for c in ids])
    missing = {c for c in ids if c is not None} - set(label)
    if missing:
        raise ValueError(
            f"{len(missing)} CustomerID in transactions have no segment, e.g. {sorted(missing)[:3]}"
        )
    unused = set(label) - {c for c in ids if c is not None}
    if unused:
        raise ValueError(
            f"{len(unused)} segment customers have no invoice, e.g. {sorted(unused)[:3]}"
        )
    cluster = np.array([label[c] if c is not None else -1 for c in ids])
    dbs = {ALL: db, KNOWN: db.subset(known)}
    for cid, name in names.items():
        dbs[name] = db.subset(cluster == cid)
    sizes = {k: v.n for k, v in dbs.items()}
    if (
        sizes[ENGAGED] + sizes[OCCASIONAL] != sizes[KNOWN]
        or sizes[KNOWN] + int((~known).sum()) != sizes[ALL]
    ):
        raise ValueError(f"Basket counts do not add up: {sizes}")
    owners = {}
    for name in SEGMENT_NAMES:
        for c in set(dbs[name].customers):
            if owners.setdefault(c, name) != name:
                raise ValueError(f"Customer {c} appears in more than one segment")
    return dbs
