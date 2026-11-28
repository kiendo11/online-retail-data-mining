"""Small hand-counted fixtures are tests only, never experimental results."""

import unittest
import numpy as np
import pandas as pd
from src.evaluation.association import score_rules, make_baskets, segmented_baskets, parse_items
from src.evaluation.clustering import aligned_profile_check


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.rules = pd.DataFrame({"antecedents": ['["A"]'], "consequents": ['["B"]']})
        self.baskets = [frozenset("AB"), frozenset("A"), frozenset("B"), frozenset("AB")]

    def test_hand_counted_metrics(self):
        r = score_rules(self.rules, self.baskets).iloc[0]
        self.assertEqual(r.joint_count, 2)
        self.assertEqual(r.support, 0.5)
        self.assertAlmostEqual(r.confidence, 2 / 3)
        self.assertAlmostEqual(r.lift, 8 / 9)

    def test_missing_antecedent_is_undefined(self):
        r = score_rules(self.rules, [frozenset("B")]).iloc[0]
        self.assertEqual(r.support, 0)
        self.assertTrue(np.isnan(r.confidence))
        self.assertTrue(np.isnan(r.lift))

    def test_wrong_supplied_metric_detected(self):
        r = score_rules(self.rules.assign(support=0.9), self.baskets).iloc[0]
        self.assertFalse(r.support_matches)

    def test_invalid_rule_inputs(self):
        for invalid in ['frozenset({"A"})', "[]", '["A", "A"]', "[123]"]:
            with self.assertRaises((ValueError, TypeError)):
                parse_items(invalid)
        with self.assertRaises(ValueError):
            score_rules(pd.concat([self.rules, self.rules]), self.baskets)
        with self.assertRaises(ValueError):
            score_rules(self.rules.assign(consequents='["A"]'), self.baskets)
        with self.assertRaises(ValueError):
            score_rules(self.rules, [])

    def test_repeated_product_and_unknown_owner(self):
        tx = pd.DataFrame(
            {
                "InvoiceNo": ["1", "1", "1", "2", "3"],
                "StockCode": ["A", "A", "B", "B", "C"],
                "CustomerID": ["x", "x", None, None, "y"],
            }
        )
        segments = pd.DataFrame({"CustomerID": ["x", "y"], "cluster": ["0", "1"]})
        baskets = make_baskets(tx)
        self.assertEqual(baskets["1"], frozenset("AB"))
        groups, coverage = segmented_baskets(tx, segments)
        self.assertEqual(groups["0"], [frozenset("AB")])
        self.assertEqual(coverage["unassigned_baskets"], 1)
        self.assertEqual(coverage["assigned_baskets"], 2)

    def test_invalid_join_rejected(self):
        tx = pd.DataFrame(
            {"InvoiceNo": ["1", "1"], "StockCode": ["A", "B"], "CustomerID": ["x", "y"]}
        )
        segments = pd.DataFrame({"CustomerID": ["x", "y"], "cluster": ["0", "1"]})
        with self.assertRaises(ValueError):
            segmented_baskets(tx, segments)
        with self.assertRaises(ValueError):
            segmented_baskets(tx, pd.concat([segments, segments]))

    def test_empty_rules_valid(self):
        result = score_rules(self.rules.iloc[:0], self.baskets)
        self.assertEqual(len(result), 0)
        self.assertIn("lift", result)

    def test_profile_label_permutation(self):
        cols = [
            "customers",
            "customer_share",
            "Recency_mean",
            "Recency_median",
            "Frequency_mean",
            "Frequency_median",
            "Monetary_mean",
            "Monetary_median",
        ]
        a = pd.DataFrame(
            [[3, 0.75, 5, 5, 1, 1, 10, 10], [1, 0.25, 1, 1, 4, 4, 80, 80]], columns=cols
        )
        self.assertTrue(aligned_profile_check(a, a.iloc[::-1]))
        b = a.copy()
        b.loc[0, "customers"] = 4
        self.assertFalse(aligned_profile_check(a, b))


if __name__ == "__main__":
    unittest.main()
