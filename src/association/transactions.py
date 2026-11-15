from pathlib import Path
import numpy as np
import pandas as pd

CLEANED_PATH = Path("data/processed/cleaned_transactions.csv")


def load_cleaned(path=CLEANED_PATH):
    return pd.read_csv(
        path,
        dtype={"InvoiceNo": "string", "StockCode": "string", "CustomerID": "string"},
        parse_dates=["InvoiceDate"],
    )


class TransactionDB:
    """Invoice baskets over integer item ids; id 0 is the most frequent StockCode (ties by code)."""

    def __init__(self, baskets, items, labels=None, invoices=None, customers=None, dates=None):
        self.baskets = baskets
        self.items = list(items)
        self.labels = labels or {}
        self.invoices = invoices if invoices is not None else [str(i) for i in range(len(baskets))]
        self.customers = customers if customers is not None else [None] * len(baskets)
        self.dates = dates if dates is not None else [None] * len(baskets)
        self.n = len(baskets)
        self.item_counts = np.zeros(len(self.items), dtype=np.int64)
        for b in baskets:
            self.item_counts[list(b)] += 1
        self._bitmaps = None

    @classmethod
    def from_dataframe(cls, df, min_items=1):
        """One basket per InvoiceNo; each StockCode once per basket, Quantity ignored."""
        pairs = df.drop_duplicates(["InvoiceNo", "StockCode"])
        freq = pairs.StockCode.value_counts()
        items = sorted(freq.index, key=lambda c: (-freq[c], c))
        index = {c: i for i, c in enumerate(items)}
        meta = df.groupby("InvoiceNo", sort=True).agg(
            CustomerID=("CustomerID", "first"), InvoiceDate=("InvoiceDate", "min")
        )
        grouped = (
            pairs.assign(item=pairs.StockCode.map(index))
            .groupby("InvoiceNo", sort=True)
            .item.apply(lambda s: tuple(sorted(s)))
        )
        keep = grouped.map(len) >= min_items
        grouped, meta = grouped[keep], meta.loc[grouped.index[keep]]
        labels = (
            df.dropna(subset=["Description"])
            .groupby("StockCode")
            .Description.agg(lambda s: s.value_counts().index[0])
            .to_dict()
        )
        return cls(
            [frozenset(b) for b in grouped],
            items,
            labels,
            grouped.index.tolist(),
            meta.CustomerID.astype(object).where(meta.CustomerID.notna(), None).tolist(),
            meta.InvoiceDate.tolist(),
        )

    def subset(self, mask):
        """Sub-database over the baskets selected by a boolean mask; item ids are preserved."""
        idx = np.flatnonzero(np.asarray(mask, dtype=bool))
        return TransactionDB(
            [self.baskets[i] for i in idx],
            self.items,
            self.labels,
            [self.invoices[i] for i in idx],
            [self.customers[i] for i in idx],
            [self.dates[i] for i in idx],
        )

    def sample_invoices(self, fraction, seed=0):
        """Sample whole invoices, never individual product lines."""
        rng = np.random.default_rng(seed)
        return self.subset(rng.random(self.n) < fraction)

    def min_count(self, min_support):
        return max(1, int(np.ceil(min_support * self.n - 1e-9)))

    def clear_cache(self):
        self._bitmaps = None

    def bitmaps(self):
        """Vertical layout: one Python int per item, bit i set if basket i contains it."""
        if self._bitmaps is None:
            bits = [0] * len(self.items)
            for t, b in enumerate(self.baskets):
                for i in b:
                    bits[i] |= 1 << t
            self._bitmaps = bits
        return self._bitmaps

    def decode(self, itemset):
        return tuple(self.items[i] for i in itemset)

    def label(self, itemset):
        return " | ".join(self.labels.get(c, c) for c in self.decode(itemset))
