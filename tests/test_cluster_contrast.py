"""Customer-level contrast checks: hand-computed 2x2 tables for the statistics, independent pandas recounts on local data."""

import math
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
    KNOWN,
)
from src.association.cluster_contrast import (
    customer_baskets,
    customer_arm,
    breadth_strata,
    mantel_haenszel,
    benjamini_hochberg,
    balance_gap,
    choose_strata,
    classify,
    item_first_dates,
    contrast_itemsets,
    contrast_rules,
    analyse,
)

try:  # `unittest discover -s tests` puts tests/ itself on sys.path
    from test_cluster_association import toy_frame, SEGMENTS, RFM
except ImportError:
    from tests.test_cluster_association import toy_frame, SEGMENTS, RFM


class StatisticsTests(unittest.TestCase):
    def test_single_table_odds_ratio_and_cmh_statistic(self):
        # a=10 b=20 | c=5 d=40: OR = 400/100 = 4; n=75, n1=30, n2=45, m1=15, m2=60; E(a)=6
        r = mantel_haenszel([10], [20], [5], [40])
        self.assertAlmostEqual(r["or_mh"], 4.0)
        variance = 30 * 45 * 15 * 60 / (75**2 * 74)
        self.assertAlmostEqual(r["chi2"], (abs(10 - 6) - 0.5) ** 2 / variance)
        self.assertAlmostEqual(r["p"], math.erfc(math.sqrt(r["chi2"] / 2)))
        self.assertLess(r["ci_lo"], 4.0)
        self.assertGreater(r["ci_hi"], 4.0)

    def test_cmh_matches_scipy_yates_relation(self):
        try:
            from scipy.stats import chi2_contingency
        except ImportError:  # scipy is only a transitive dependency
            self.skipTest("scipy not installed")
        a, b, c, d = 10, 20, 5, 40
        n = a + b + c + d
        yates = chi2_contingency([[a, b], [c, d]], correction=True)[0]
        self.assertAlmostEqual(
            mantel_haenszel([a], [b], [c], [d])["chi2"], yates * (n - 1) / n, places=9
        )

    def test_two_strata_mantel_haenszel_odds_ratio(self):
        # stratum 1: (10,20,5,40) n=75 -> ad/n=400/75, bc/n=100/75; stratum 2: (8,8,4,12) n=32 -> 96/32=3, 32/32=1
        r = mantel_haenszel([10, 8], [20, 8], [5, 4], [40, 12])
        self.assertAlmostEqual(r["or_mh"], (400 / 75 + 3) / (100 / 75 + 1))

    def test_stratification_removes_confounding_that_crude_odds_ratio_shows(self):
        # low breadth: engaged 10 (1 has) vs occasional 90 (9 has); high breadth: engaged 90 (63) vs occasional 10 (7): 10% and 70% in both arms
        a, b, c, d = np.array([1, 63]), np.array([9, 27]), np.array([9, 7]), np.array([81, 3])
        r = mantel_haenszel(a, b, c, d)
        crude = (a.sum() * d.sum()) / (b.sum() * c.sum())
        self.assertAlmostEqual(
            crude, 64 * 84 / (36 * 16)
        )  # 9.33 although the rate is 10% / 70% in both arms
        self.assertAlmostEqual(r["or_mh"], 1.0, places=9)
        self.assertGreater(r["p"], 0.5)

    def test_strata_missing_one_cluster_are_dropped_and_zero_cells_use_haldane(self):
        r = mantel_haenszel(
            [5, 3], [5, 7], [0, 0], [10, 0]
        )  # second stratum has no occasional customers
        self.assertEqual(r["strata_used"], 1)
        self.assertTrue(r["haldane"])
        self.assertTrue(np.isfinite(r["or_mh"]))
        self.assertTrue(np.isnan(mantel_haenszel([1], [1], [0], [0])["or_mh"]))

    def test_benjamini_hochberg(self):
        np.testing.assert_allclose(benjamini_hochberg([0.01, 0.02, 0.03, 0.04, 0.05]), [0.05] * 5)
        np.testing.assert_allclose(benjamini_hochberg([0.001, 0.2, 0.04]), [0.003, 0.2, 0.06])
        self.assertEqual(len(benjamini_hochberg([])), 0)

    def test_classification_rules(self):
        base = dict(or_mh=3.0, ci_lo=1.5, ci_hi=6.0, q=0.01, n_engaged=100, n_occasional=100)
        self.assertEqual(classify(base), "engaged_higher")
        self.assertEqual(
            classify({**base, "or_mh": 0.3, "ci_lo": 0.15, "ci_hi": 0.6}), "occasional_higher"
        )
        self.assertEqual(classify({**base, "q": 0.2}), "no_clear_difference")
        self.assertEqual(
            classify({**base, "or_mh": 1.2, "ci_lo": 1.05, "ci_hi": 1.4}), "no_clear_difference"
        )  # clear but small
        self.assertEqual(classify({**base, "n_occasional": 10}), "insufficient")

    def test_balance_gap(self):
        breadth = np.array([10, 20, 10, 20, 10, 40, 10, 40])
        arm = np.array([0, 0, 1, 1, 0, 0, 1, 1])
        stratum = np.array([0, 1, 0, 1, 0, 1, 0, 1])
        self.assertAlmostEqual(
            balance_gap(breadth, arm, stratum), (math.log(1.0) * 4 + abs(math.log(30 / 30)) * 4) / 8
        )
        shifted = np.array(
            [10, 20, 20, 40, 10, 40, 20, 40]
        )  # occasional customers twice as broad in stratum 0
        self.assertGreater(balance_gap(shifted, arm, np.array([0, 1, 0, 1, 0, 1, 0, 1])), 0)


class CustomerBasketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = TransactionDB.from_dataframe(toy_frame())
        names = name_segments(SEGMENTS, RFM)
        cls.known = segment_databases(cls.db, SEGMENTS, names)[KNOWN]
        cls.cdb = customer_baskets(cls.known)
        cls.arm = customer_arm(cls.cdb, SEGMENTS, names)
        cls.names = names

    def test_one_basket_per_customer_is_union_of_invoices(self):
        decoded = {
            c: set(self.cdb.decode(sorted(b))) for c, b in zip(self.cdb.customers, self.cdb.baskets)
        }
        self.assertEqual(
            decoded, {"E1": {"a", "b"}, "E2": {"a", "b", "c"}, "O1": {"a", "c"}, "O2": {"a", "b"}}
        )
        self.assertEqual(self.cdb.items, self.db.items)

    def test_arm_follows_profile_not_label_number(self):
        self.assertEqual(self.arm.tolist(), [0, 0, 1, 1])
        flipped = SEGMENTS.assign(cluster=1 - SEGMENTS.cluster)
        names = name_segments(flipped, RFM)
        np.testing.assert_array_equal(customer_arm(self.cdb, flipped, names), self.arm)

    def test_last_purchase_and_first_sale_dates(self):
        launch = item_first_dates(self.db)
        e1_last = max(d for c, d in zip(self.known.customers, self.known.dates) if c == "E1")
        self.assertEqual(pd.Timestamp(self.cdb.dates[self.cdb.customers.index("E1")]), e1_last)
        z = self.db.items.index("z")
        first_z = min(
            d for b, d in zip(self.db.baskets, self.db.dates) if z in b
        )  # the invoice without CustomerID
        self.assertEqual(pd.Timestamp(launch[z]), first_z)

    def test_itemset_counts_by_hand(self):
        a, b, c = (self.db.items.index(x) for x in "abc")
        # one stratum, so code = arm: engaged E1 {a,b}, E2 {a,b,c}; occasional O1 {a,c}, O2 {a,b}
        out = contrast_itemsets(
            self.cdb, self.arm, 1, [tuple(sorted((a, b))), tuple(sorted((a, c)))]
        )
        ab, ac = out.iloc[0], out.iloc[1]
        self.assertEqual(
            (ab.has_engaged, ab.has_occasional, ab.n_engaged, ab.n_occasional), (2, 1, 2, 2)
        )
        self.assertAlmostEqual(ab.share_engaged, 1.0)
        self.assertAlmostEqual(ab.share_occasional, 0.5)
        self.assertEqual((ac.has_engaged, ac.has_occasional), (1, 1))
        rules = contrast_rules(
            self.cdb, self.arm, 1, pd.DataFrame({"antecedent": [(a,)], "consequent": [(b,)]})
        )
        # P(b | a): engaged 2 of 2 with a; occasional 1 of 2 with a (O1 has a but not b)
        self.assertAlmostEqual(rules.confidence_engaged.iloc[0], 1.0)
        self.assertAlmostEqual(rules.confidence_occasional.iloc[0], 0.5)
        self.assertEqual((rules.n_engaged.iloc[0], rules.n_occasional.iloc[0]), (2, 2))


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
        rfm = pd.read_csv(RFM_PATH, dtype={"CustomerID": "string"})
        cls.names = name_segments(cls.segments, rfm)
        cls.cdb = customer_baskets(segment_databases(cls.db, cls.segments, cls.names)[KNOWN])
        cls.arm = customer_arm(cls.cdb, cls.segments, cls.names)
        cls.launch = item_first_dates(cls.db)

    def test_customers_per_cluster(self):
        self.assertEqual((int((self.arm == 0).sum()), int((self.arm == 1).sum())), (1662, 2672))
        self.assertEqual(self.cdb.n, 4334)

    def test_breadth_matches_pandas_distinct_stockcodes(self):
        distinct = self.df.dropna(subset=["CustomerID"]).groupby("CustomerID").StockCode.nunique()
        breadth, inner, stratum = breadth_strata(self.cdb, 5)
        np.testing.assert_array_equal(breadth, distinct.loc[self.cdb.customers].to_numpy())
        np.testing.assert_array_equal(stratum, np.digitize(breadth, inner))

    def test_itemset_counts_recounted_with_pandas(self):
        items, _, used, _ = analyse(self.cdb, self.arm, 0.03, 5)
        sample = items.sample(n=20, random_state=1)
        label = dict(zip(self.segments.CustomerID.astype(str), self.segments.cluster))
        bought = self.df.dropna(subset=["CustomerID"]).groupby("CustomerID").StockCode.agg(set)
        engaged_ids = {c for c in bought.index if self.names[label[str(c)]] == ENGAGED}
        for _, r in sample.iterrows():
            codes = set(r["itemset"].split())
            who = {c for c, s in bought.items() if codes <= s}
            self.assertEqual(r["has_engaged"], len(who & engaged_ids))
            self.assertEqual(r["has_occasional"], len(who - engaged_ids))
            self.assertEqual(r["n_engaged"], 1662)
            self.assertEqual(r["n_occasional"], 2672)

    def test_mantel_haenszel_recomputed_independently(self):
        items, _, _, _ = analyse(self.cdb, self.arm, 0.05, 10)
        row = items.iloc[0]
        label = dict(zip(self.segments.CustomerID.astype(str), self.segments.cluster))
        bought = self.df.dropna(subset=["CustomerID"]).groupby("CustomerID").StockCode.agg(set)
        breadth = bought.map(len)
        inner = np.unique(np.quantile(breadth.to_numpy(), np.linspace(0, 1, 11))[1:-1])
        stratum = pd.Series(np.digitize(breadth.to_numpy(), inner), index=breadth.index)
        codes = set(row["itemset"].split())
        num = den = 0.0
        for s in range(stratum.max() + 1):
            ids = stratum.index[stratum == s]
            a = b = c = d = 0
            for cid in ids:
                engaged = self.names[label[str(cid)]] == ENGAGED
                has = codes <= bought[cid]
                a, b, c, d = (
                    a + (engaged and has),
                    b + (engaged and not has),
                    c + ((not engaged) and has),
                    d + ((not engaged) and not has),
                )
            n = a + b + c + d
            if (a + b) and (c + d):
                num += a * d / n
                den += b * c / n
        self.assertAlmostEqual(row["or_mh"], num / den, places=9)

    def test_rule_confidence_recounted(self):
        _, rules, _, _ = analyse(self.cdb, self.arm, 0.03, 5)
        pick = rules[rules.classification != "insufficient"].sample(n=15, random_state=2)
        label = dict(zip(self.segments.CustomerID.astype(str), self.segments.cluster))
        bought = self.df.dropna(subset=["CustomerID"]).groupby("CustomerID").StockCode.agg(set)
        for _, r in pick.iterrows():
            ant, cons = set(r["antecedent"].split()), set(r["consequent"].split())
            for arm, column in (
                (ENGAGED, "confidence_engaged"),
                ("occasional", "confidence_occasional"),
            ):
                members = [
                    c
                    for c in bought.index
                    if (self.names[label[str(c)]] == ENGAGED) == (arm == ENGAGED)
                ]
                with_a = [c for c in members if ant <= bought[c]]
                both = [c for c in with_a if cons <= bought[c]]
                self.assertAlmostEqual(r[column], len(both) / len(with_a))

    def test_exposure_adjustment_only_removes_customers_who_stopped_before_launch(self):
        plain, _, _, _ = analyse(self.cdb, self.arm, 0.05, 5)
        adjusted, _, _, _ = analyse(
            self.cdb, self.arm, 0.05, 5, launch=self.launch, apply_exposure=True
        )
        self.assertTrue((adjusted.n_engaged <= plain.n_engaged).all())
        self.assertTrue((adjusted.n_occasional <= plain.n_occasional).all())
        self.assertTrue((adjusted.has_occasional <= plain.has_occasional).all())
        self.assertTrue((plain.n_occasional - adjusted.n_occasional > 0).any())

    def test_label_swap_does_not_change_results(self):
        swapped = self.segments.assign(cluster=1 - self.segments.cluster)
        rfm = pd.read_csv(RFM_PATH, dtype={"CustomerID": "string"})
        names = name_segments(swapped, rfm)
        np.testing.assert_array_equal(customer_arm(self.cdb, swapped, names), self.arm)

    def test_choose_strata_prefers_balance(self):
        k, table = choose_strata(self.cdb, self.arm)
        self.assertLessEqual(float(table[table.strata_requested == k].balance_gap.iloc[0]), 0.05)
        self.assertTrue(
            (table[table.strata_requested < k].balance_gap > 0.05).all()
        )  # smallest acceptable number


if __name__ == "__main__":
    unittest.main()
