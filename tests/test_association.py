"""Association checks: hand-computed baskets for exact values, brute force for equivalence, local data for integration."""

import unittest
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
from src.association.transactions import TransactionDB, load_cleaned, CLEANED_PATH
from src.association.apriori import apriori, apriori_classic, TimeBudgetExceeded
from src.association.fpgrowth import fpgrowth
from src.association.rules import generate_rules
from src.association.robustness import (
    rule_customer_support,
    temporal_halves,
    holdout_metrics,
    basket_indices,
)


def toy_db(baskets):
    items = sorted({i for b in baskets for i in b})
    index = {c: i for i, c in enumerate(items)}
    return TransactionDB([frozenset(index[i] for i in b) for b in baskets], items)


def brute_force(db, min_count, max_len=None):
    out = {}
    universe = sorted({i for b in db.baskets for i in b})
    for k in range(1, (max_len or len(universe)) + 1):
        found = False
        for c in combinations(universe, k):
            n = sum(set(c) <= b for b in db.baskets)
            if n >= min_count:
                out[c], found = n, True
        if not found:
            break
    return out


class SmallDataTests(unittest.TestCase):
    BASKETS = [
        ["bread", "milk"],
        ["bread", "diaper", "beer", "eggs"],
        ["milk", "diaper", "beer", "cola"],
        ["bread", "milk", "diaper", "beer"],
        ["bread", "milk", "diaper", "cola"],
    ]

    def test_known_counts_and_rule_metrics(self):
        db = toy_db(self.BASKETS)
        counts = apriori(db, 0.4)
        by_name = {db.decode(k): c for k, c in counts.items()}
        self.assertEqual(by_name[("beer", "diaper")], 3)
        self.assertEqual(by_name[("bread", "diaper", "milk")], 2)
        self.assertNotIn(("eggs",), by_name)
        rules = generate_rules(counts, db, 0.0, max_consequent_len=None)
        row = rules[
            [
                (db.decode(a), db.decode(c)) == (("beer",), ("diaper",))
                for a, c in zip(rules.antecedent, rules.consequent)
            ]
        ].iloc[0]
        self.assertAlmostEqual(row.support, 3 / 5)
        self.assertAlmostEqual(row.confidence, 1.0)
        self.assertAlmostEqual(row.lift, 1.0 / (4 / 5))
        self.assertAlmostEqual(row.leverage, 3 / 5 - (3 / 5) * (4 / 5))
        self.assertTrue(np.isinf(row.conviction))

    def test_algorithms_match_brute_force_on_random_data(self):
        rng = np.random.default_rng(7)
        for trial in range(25):
            n_items = int(rng.integers(4, 9))
            baskets = [
                rng.choice(n_items, size=int(rng.integers(1, n_items + 1)), replace=False)
                for _ in range(int(rng.integers(8, 40)))
            ]
            db = toy_db([[f"p{i}" for i in b] for b in baskets])
            support = float(rng.choice([0.1, 0.2, 0.35]))
            for max_len in (None, 2):
                expected = brute_force(db, db.min_count(support), max_len)
                self.assertEqual(apriori(db, support, max_len), expected, f"apriori trial {trial}")
                self.assertEqual(
                    fpgrowth(db, support, max_len), expected, f"fpgrowth trial {trial}"
                )
                self.assertEqual(
                    apriori_classic(db, support, max_len), expected, f"classic trial {trial}"
                )

    def test_from_dataframe_dedupes_items_and_ignores_quantity(self):
        df = pd.DataFrame(
            {
                "InvoiceNo": ["1", "1", "1", "2", "2", "3"],
                "StockCode": ["A", "A", "B", "A", "C", "B"],
                "Description": ["a", "a", "b", "a", "c", "b"],
                "Quantity": [100, 5, 1, 1, 1, 1],
                "CustomerID": ["9", "9", "9", None, None, "8"],
                "InvoiceDate": pd.to_datetime(["2011-01-01"] * 6),
            }
        )
        db = TransactionDB.from_dataframe(df)
        self.assertEqual(db.n, 3)
        self.assertEqual(sorted(len(b) for b in db.baskets), [1, 2, 2])
        self.assertEqual(db.items[0], "A")
        self.assertEqual(db.customers, ["9", None, "8"])
        self.assertEqual(TransactionDB.from_dataframe(df, min_items=2).n, 2)

    def test_support_uses_ceil_threshold(self):
        db = toy_db(self.BASKETS)
        self.assertEqual(db.min_count(0.4), 2)
        self.assertEqual(db.min_count(0.41), 3)


class RobustnessTests(unittest.TestCase):
    def test_customer_support_counts_distinct_known_customers(self):
        db = TransactionDB([frozenset({0, 1})] * 4, ["a", "b"], customers=["c1", "c1", "c2", None])
        rules = generate_rules(apriori(db, 0.5), db, 0.0)
        table, n_customers = rule_customer_support(db, rules[[a == (0,) for a in rules.antecedent]])
        row = table.iloc[0]
        self.assertEqual(
            (n_customers, row.invoices, row.known_invoices, row.customers), (2, 4, 3, 2)
        )
        self.assertAlmostEqual(row.customer_support, 1.0)
        self.assertAlmostEqual(row.invoices_per_customer, 1.5)

    def test_temporal_halves_and_holdout_use_only_later_baskets(self):
        stamp = lambda d: pd.Timestamp(f"2011-01-{d:02d}")
        baskets = [{0, 1}, {0}, {1}, {0, 1}, {0}, {0, 1}]
        days = [5, 6, 4, 1, 3, 2]
        db = TransactionDB(
            [frozenset(b) for b in baskets], ["a", "b"], dates=[stamp(d) for d in days]
        )
        early, late = temporal_halves(db)
        self.assertEqual((early.n, late.n), (3, 3))
        self.assertTrue(max(early.dates) < min(late.dates))
        held = holdout_metrics(pd.DataFrame({"antecedent": [(0,)], "consequent": [(1,)]}), late)
        self.assertEqual(held.test_count[0], 1)
        self.assertAlmostEqual(held.test_confidence[0], 0.5)
        self.assertAlmostEqual(held.test_lift[0], 0.5 / (2 / 3))

    def test_basket_indices_round_trip(self):
        idx = [0, 3, 7, 8, 15, 16, 20]
        self.assertEqual(basket_indices(sum(1 << i for i in idx), 21).tolist(), idx)


@unittest.skipUnless(Path(CLEANED_PATH).exists(), "cleaned_transactions.csv not generated locally")
class LocalDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = load_cleaned()
        cls.db = TransactionDB.from_dataframe(cls.df)

    def test_basket_construction(self):
        self.assertEqual(self.db.n, self.df.InvoiceNo.nunique())
        self.assertEqual(len(self.db.items), self.df.StockCode.nunique())
        self.assertEqual(
            sum(len(b) for b in self.db.baskets),
            len(self.df.drop_duplicates(["InvoiceNo", "StockCode"])),
        )
        self.assertTrue((np.diff(self.db.item_counts) <= 0).all())

    def test_algorithms_agree_on_real_baskets(self):
        a, f, c = apriori(self.db, 0.02), fpgrowth(self.db, 0.02), apriori_classic(self.db, 0.02)
        self.assertGreater(len(a), 298)
        self.assertEqual(a, f)
        self.assertEqual(a, c)

    def test_classic_time_budget(self):
        with self.assertRaises(TimeBudgetExceeded):
            apriori_classic(self.db, 0.02, max_seconds=0)

    def test_sampling_keeps_whole_invoices(self):
        part = self.db.sample_invoices(0.3, seed=1)
        full = dict(zip(self.db.invoices, self.db.baskets))
        self.assertTrue(all(full[i] == b for i, b in zip(part.invoices, part.baskets)))
        self.assertLess(part.n, self.db.n)


if __name__ == "__main__":
    unittest.main()
