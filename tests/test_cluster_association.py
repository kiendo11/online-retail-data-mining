"""Cluster-wise association checks: hand-computed toy data for exact values, local data for end-to-end recounts."""

import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from src.association.transactions import TransactionDB, load_cleaned, CLEANED_PATH
from src.association.segments import (
    SEGMENTS_PATH,
    RFM_PATH,
    load_segments,
    name_segments,
    segment_databases,
    ENGAGED,
    OCCASIONAL,
    KNOWN,
    ALL,
)
from src.association.cluster_arm import (
    mine,
    compare_rules,
    bootstrap_rules,
    random_customer_split,
    jaccard,
    rule_keys,
    GROUPS,
)

# customer -> baskets. E1/E2 are the recent, frequent customers (cluster 1 below); O1/O2 the occasional ones (cluster 0).
TOY = {
    "E1": [["a", "b"], ["a", "b"]],
    "E2": [["a", "b", "c"], ["c"]],
    "O1": [["a", "c"], ["a", "c"]],
    "O2": [["a", "b"], ["a", "b"]],
    None: [["z", "a"]],
}
SEGMENTS = pd.DataFrame(
    {"CustomerID": pd.Series(["E1", "E2", "O1", "O2"], dtype="string"), "cluster": [1, 1, 0, 0]}
)
RFM = pd.DataFrame(
    {
        "CustomerID": pd.Series(["E1", "E2", "O1", "O2"], dtype="string"),
        "Recency": [5, 8, 120, 90],
        "Frequency": [5, 4, 1, 2],
        "Monetary": [900.0, 700.0, 50.0, 80.0],
    }
)


def toy_frame(toy=TOY):
    rows, n = [], 0
    for customer, baskets in toy.items():
        for basket in baskets:
            n += 1
            for code in basket:
                rows.append(
                    dict(
                        InvoiceNo=f"{n:03d}",
                        StockCode=code,
                        Description=code.upper(),
                        CustomerID=customer,
                        InvoiceDate=pd.Timestamp("2011-01-01") + pd.Timedelta(days=n),
                    )
                )
    df = pd.DataFrame(rows)
    df["CustomerID"] = df.CustomerID.astype("string")
    return df


def toy_dbs(segments=SEGMENTS):
    db = TransactionDB.from_dataframe(toy_frame())
    return db, segment_databases(db, segments, name_segments(segments, RFM))


class SegmentTests(unittest.TestCase):
    def test_groups_partition_invoices_and_share_item_ids(self):
        db, dbs = toy_dbs()
        self.assertEqual(
            (dbs[ALL].n, dbs[KNOWN].n, dbs[ENGAGED].n, dbs[OCCASIONAL].n), (9, 8, 4, 4)
        )
        no_id = [i for i, c in zip(db.invoices, db.customers) if c is None]
        self.assertEqual(len(no_id), 1)
        for name in (ENGAGED, OCCASIONAL, KNOWN):
            self.assertFalse(set(no_id) & set(dbs[name].invoices))
        self.assertFalse(set(dbs[ENGAGED].invoices) & set(dbs[OCCASIONAL].invoices))
        for name in GROUPS:
            self.assertEqual(dbs[name].items, db.items)

    def test_names_follow_profile_not_label_number(self):
        flipped = SEGMENTS.assign(cluster=1 - SEGMENTS.cluster)
        self.assertEqual(name_segments(SEGMENTS, RFM), {1: ENGAGED, 0: OCCASIONAL})
        self.assertEqual(name_segments(flipped, RFM), {0: ENGAGED, 1: OCCASIONAL})
        _, dbs_a = toy_dbs(SEGMENTS)
        _, dbs_b = toy_dbs(flipped)
        for name in (ENGAGED, OCCASIONAL):
            self.assertEqual(dbs_a[name].invoices, dbs_b[name].invoices)

    def test_ambiguous_profile_is_rejected(self):
        mixed = RFM.assign(Frequency=[1, 1, 9, 9])
        with self.assertRaises(ValueError):
            name_segments(SEGMENTS, mixed)

    def test_malformed_segment_files_are_rejected(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            for name, frame in {
                "dup": pd.concat([SEGMENTS, SEGMENTS.head(1)]),
                "labels": SEGMENTS.assign(cluster=[0, 1, 2, 2]),
                "cols": SEGMENTS.rename(columns={"cluster": "segment"}),
            }.items():
                path = Path(tmp) / f"{name}.csv"
                frame.to_csv(path, index=False)
                with self.assertRaises(ValueError, msg=name):
                    load_segments(path)

    def test_customer_without_segment_is_rejected(self):
        db = TransactionDB.from_dataframe(toy_frame())
        short = SEGMENTS[SEGMENTS.CustomerID != "O2"]
        with self.assertRaises(ValueError):
            segment_databases(db, short, {1: ENGAGED, 0: OCCASIONAL})


class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db, cls.dbs = toy_dbs()
        cls.results = {g: mine(cls.dbs[g], min_support=0.5) for g in (ENGAGED, OCCASIONAL)}
        cls.table = compare_rules(cls.dbs, cls.results)

    def row(self, ant, cons):
        a, c = (self.db.items.index(ant),), (self.db.items.index(cons),)
        match = self.table[
            [x == a and y == c for x, y in zip(self.table.ant_ids, self.table.cons_ids)]
        ]
        self.assertEqual(len(match), 1)
        return match.iloc[0]

    def test_categories(self):
        self.assertEqual(self.row("a", "b").category, "both")
        self.assertEqual(self.row("b", "a").category, "both")
        self.assertEqual(self.row("a", "c").category, "occasional_only")
        self.assertEqual(self.row("c", "a").category, "occasional_only")
        self.assertEqual(len(self.table), 4)

    def test_cross_cluster_metrics_by_hand(self):
        # a => c measured in the engaged cluster: baskets {a,b},{a,b},{a,b,c},{c}: both=1, a=3, c=2, n=4
        r = self.row("a", "c")
        self.assertEqual(
            (
                r.count_engaged,
                r.antecedent_count_engaged,
                r.consequent_count_engaged,
                r.n_baskets_engaged,
            ),
            (1, 3, 2, 4),
        )
        self.assertAlmostEqual(r.support_engaged, 1 / 4)
        self.assertAlmostEqual(r.confidence_engaged, 1 / 3)
        self.assertAlmostEqual(r.lift_engaged, (1 / 3) / (2 / 4))
        self.assertEqual(r.status_engaged, "infrequent")  # 1 < min_count 2
        self.assertEqual(r.status_occasional, "mined")
        self.assertAlmostEqual(r.delta_confidence, r.confidence_engaged - r.confidence_occasional)

    def test_mined_rules_are_exactly_the_union(self):
        union = rule_keys(self.results[ENGAGED][1]) | rule_keys(self.results[OCCASIONAL][1])
        self.assertEqual(union, set(zip(self.table.ant_ids, self.table.cons_ids)))

    def test_bootstrap_shapes_and_bounds(self):
        pairs = list(zip(self.table.ant_ids, self.table.cons_ids))
        conf, lift = bootstrap_rules(self.dbs[ENGAGED], pairs, reps=40, seed=1)
        self.assertEqual(conf.shape, (40, len(pairs)))
        finite = conf[np.isfinite(conf)]
        self.assertTrue(((finite >= 0) & (finite <= 1.0000001)).all())

    def test_jaccard(self):
        self.assertAlmostEqual(jaccard({1, 2, 3}, {2, 3, 4}), 2 / 4)
        self.assertTrue(np.isnan(jaccard(set(), set())))


@unittest.skipUnless(
    all(Path(p).exists() for p in (CLEANED_PATH, SEGMENTS_PATH, RFM_PATH)),
    "cleaned transactions, customer_segments.csv or customer_rfm.csv not generated locally",
)
class LocalDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = load_cleaned()
        cls.db = TransactionDB.from_dataframe(cls.df)
        cls.segments = load_segments()
        cls.rfm = pd.read_csv(RFM_PATH, dtype={"CustomerID": "string"})
        cls.names = name_segments(cls.segments, cls.rfm)
        cls.dbs = segment_databases(cls.db, cls.segments, cls.names)

    def test_invoice_counts_match_independent_pandas_count(self):
        merged = self.df.merge(self.segments, on="CustomerID", how="left", validate="many_to_one")
        for cid, name in self.names.items():
            self.assertEqual(
                self.dbs[name].n, merged.loc[merged.cluster == cid, "InvoiceNo"].nunique()
            )
        self.assertEqual(self.dbs[ALL].n, self.df.InvoiceNo.nunique())
        self.assertEqual(
            self.dbs[KNOWN].n, self.df.loc[self.df.CustomerID.notna(), "InvoiceNo"].nunique()
        )
        self.assertEqual(self.dbs[ENGAGED].n + self.dbs[OCCASIONAL].n, self.dbs[KNOWN].n)
        self.assertEqual(
            len({c for c in self.dbs[ENGAGED].customers})
            + len({c for c in self.dbs[OCCASIONAL].customers}),
            len(self.segments),
        )

    def test_rule_metrics_recounted_from_raw_transactions(self):
        merged = self.df.merge(self.segments, on="CustomerID", how="inner", validate="many_to_one")
        for cid, name in self.names.items():
            sub = merged[merged.cluster == cid]
            baskets = sub.groupby("InvoiceNo").StockCode.agg(frozenset)
            db = self.dbs[name]
            _, rules, _ = mine(db, min_support=0.01)
            self.assertGreater(len(rules), 0)
            pick = rules.sample(n=min(20, len(rules)), random_state=3)
            for ant, cons, count, conf, lift in zip(
                pick.antecedent, pick.consequent, pick["count"], pick.confidence, pick.lift
            ):
                a, c = set(db.decode(ant)), set(db.decode(cons))
                n_ab = sum(1 for b in baskets if (a | c) <= b)
                n_a = sum(1 for b in baskets if a <= b)
                n_c = sum(1 for b in baskets if c <= b)
                self.assertEqual(n_ab, count)
                self.assertAlmostEqual(n_ab / n_a, conf)
                self.assertAlmostEqual((n_ab / n_a) / (n_c / len(baskets)), lift)
            self.assertEqual(len(baskets), db.n)

    def test_swapping_cluster_labels_does_not_change_groups(self):
        swapped = self.segments.assign(cluster=1 - self.segments.cluster)
        dbs = segment_databases(self.db, swapped, name_segments(swapped, self.rfm))
        for name in (ENGAGED, OCCASIONAL):
            self.assertEqual(dbs[name].invoices, self.dbs[name].invoices)

    def test_random_split_partitions_known_invoices_by_customer(self):
        small, large = random_customer_split(self.dbs[KNOWN], self.dbs[OCCASIONAL].n, seed=2)
        self.assertEqual(small.n + large.n, self.dbs[KNOWN].n)
        self.assertFalse(set(small.invoices) & set(large.invoices))
        self.assertFalse(set(small.customers) & set(large.customers))
        self.assertLess(abs(small.n - self.dbs[OCCASIONAL].n), 60)

    def test_bootstrap_interval_contains_point_estimate_for_most_rules(self):
        db = self.dbs[ENGAGED]
        _, rules, _ = mine(db, min_support=0.01)
        pairs = list(zip(rules.antecedent, rules.consequent))[:120]
        conf, _ = bootstrap_rules(db, pairs, reps=100, seed=0)
        lo, hi = np.nanpercentile(conf, [2.5, 97.5], axis=0)
        inside = (rules.confidence.to_numpy()[:120] >= lo - 1e-6) & (
            rules.confidence.to_numpy()[:120] <= hi + 1e-6
        )
        self.assertGreater(inside.mean(), 0.9)


if __name__ == "__main__":
    unittest.main()
