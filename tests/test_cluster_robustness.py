import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.association import cluster_robustness as rb
from src.association import cluster_diagnostics as dg
from src.association.segments import load_segments

ASSIGNMENTS = Path("data/processed/clustering_assignments.csv")
SEGMENTS = Path("data/processed/customer_segments.csv")


def rfm_frame():
    # customers 1-3 recent and frequent, 4-6 old and rare
    return pd.DataFrame(
        {
            "CustomerID": pd.array(["1", "2", "3", "4", "5", "6"], dtype="string"),
            "Recency": [5, 10, 20, 200, 250, 300],
            "Frequency": [10, 8, 6, 1, 1, 2],
            "Monetary": [900, 800, 700, 50, 60, 70],
        }
    )


class ExtractAssignment(unittest.TestCase):
    def test_extract_filters_one_config_in_handoff_format(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.csv"
            pd.DataFrame(
                {
                    "config_id": ["x"] * 3 + ["y"] * 3,
                    "CustomerID": [1, 2, 3, 1, 2, 3],
                    "cluster": [0, 1, 1, 1, 0, 0],
                }
            ).to_csv(src, index=False)
            path = rb.extract_assignment("x", src, Path(d) / "out")
            seg = load_segments(path)
            self.assertEqual(list(seg.columns), ["CustomerID", "cluster"])
            self.assertEqual(dict(zip(seg.CustomerID, seg.cluster)), {"1": 0, "2": 1, "3": 1})

    def test_unknown_config_raises(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.csv"
            pd.DataFrame({"config_id": ["x"], "CustomerID": [1], "cluster": [0]}).to_csv(
                src, index=False
            )
            with self.assertRaises(ValueError):
                rb.extract_assignment("nope", src, Path(d))


class Agreement(unittest.TestCase):
    def named(self, labels):
        seg = pd.DataFrame(
            {"CustomerID": pd.array(list("123456"), dtype="string"), "cluster": labels}
        )
        return rb.named_labels(seg, rfm_frame())[0]

    def test_label_swap_gives_identical_named_partition(self):
        a, b = self.named([0, 0, 0, 1, 1, 1]), self.named([1, 1, 1, 0, 0, 0])
        self.assertTrue(a.equals(b))
        result = rb.agreement(a, b)
        self.assertEqual((result["ari"], result["agreement"]), (1.0, 1.0))

    def test_agreement_by_hand(self):
        a, b = self.named([0, 0, 0, 1, 1, 1]), self.named([0, 0, 1, 1, 1, 1])
        result = rb.agreement(a, b)
        self.assertAlmostEqual(result["agreement"], 5 / 6)
        self.assertEqual(
            (result["moved_engaged_to_occasional"], result["moved_occasional_to_engaged"]), (1, 0)
        )

    def test_different_customers_raise(self):
        a = pd.Series(["engaged", "occasional"], index=["1", "2"])
        with self.assertRaises(ValueError):
            rb.agreement(a, pd.Series(["engaged", "occasional"], index=["1", "3"]))


class Criteria(unittest.TestCase):
    def summary(self, rules, items, items_exposure):
        return {
            "rule_classes": rules,
            "itemset_classes": items,
            "itemset_classes_exposure_adjusted": items_exposure,
        }

    def test_pass_and_fail_by_hand(self):
        items = pd.DataFrame(
            {"crude_or": [8.0, 10.0], "or_mh": [1.0, 2.0]}
        )  # medians 9 and 1.5 -> ratio 1/6
        good = rb.criteria(
            self.summary(
                {
                    "engaged_higher": 1,
                    "occasional_higher": 0,
                    "no_clear_difference": 99,
                    "insufficient": 50,
                },
                {"engaged_higher": 100},
                {"engaged_higher": 40},
            ),
            items,
        )
        self.assertTrue(good["robust"])
        self.assertAlmostEqual(good["rule_higher_share"], 0.01)
        self.assertAlmostEqual(good["or_ratio"], 1.5 / 9.0)
        bad = rb.criteria(
            self.summary(
                {
                    "engaged_higher": 10,
                    "occasional_higher": 0,
                    "no_clear_difference": 90,
                    "insufficient": 0,
                },
                {"engaged_higher": 100},
                {"engaged_higher": 90},
            ),
            items,
        )
        self.assertFalse(bad["pass_a"])
        self.assertFalse(bad["pass_c"])
        self.assertFalse(bad["robust"])


class JointStrata(unittest.TestCase):
    def test_strata_partition_and_balance(self):
        breadth = np.array([1, 1, 5, 5, 9, 9, 9, 9])
        invoices = np.array([1, 3, 1, 3, 1, 3, 1, 3])
        stratum = dg.joint_strata(breadth, invoices, 2, 2)
        self.assertEqual(len(stratum), 8)
        self.assertEqual(sorted(set(stratum)), list(range(int(stratum.max()) + 1)))  # compact ids
        arm = np.array([0, 1, 0, 1, 0, 1, 0, 1])
        self.assertTrue(
            math.isnan(dg.invoice_gap(invoices, arm, stratum))
            or dg.invoice_gap(invoices, arm, stratum) >= 0
        )
        # joint cells with both arms present contribute: (9,1) holds customers 4 and 6 (arms 0 and 0 -> excluded), so only mixed cells count
        mixed = np.array([0, 1, 0, 1, 0, 1, 1, 0])
        self.assertEqual(
            dg.invoice_gap(invoices, mixed, stratum), 0.0
        )  # within each shared cell both arms have the same invoice count
        self.assertEqual(
            dg.invoice_gap(invoices, arm, np.zeros(8, dtype=int)), abs(math.log(1 / 3))
        )


@unittest.skipUnless(ASSIGNMENTS.exists() and SEGMENTS.exists(), "clustering outputs not generated")
class RealData(unittest.TestCase):
    def test_primary_config_equals_shipped_segments(self):
        table = pd.read_csv(ASSIGNMENTS, dtype={"CustomerID": "string"})
        part = (
            table[table.config_id == rb.PRIMARY_ID][["CustomerID", "cluster"]]
            .sort_values("CustomerID")
            .reset_index(drop=True)
        )
        seg = (
            load_segments(SEGMENTS)
            .sort_values("CustomerID")
            .reset_index(drop=True)
            .astype({"cluster": "int64"})
        )
        self.assertTrue(part.equals(seg))

    def test_alternative_is_two_clusters_over_same_customers(self):
        table = pd.read_csv(ASSIGNMENTS, dtype={"CustomerID": "string"})
        alt = table[table.config_id == rb.DEFAULT_ALTERNATIVES[0]]
        self.assertEqual(alt.CustomerID.nunique(), 4334)
        self.assertEqual(set(alt.cluster), {0, 1})
        self.assertEqual(set(alt.CustomerID), set(load_segments(SEGMENTS).CustomerID))


if __name__ == "__main__":
    unittest.main()
