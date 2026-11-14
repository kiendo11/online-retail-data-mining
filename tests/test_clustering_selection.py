"""Verify final handoff and label-invariant comparison on actual customers."""

import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.clustering.selection import SELECTED, ALTERNATIVE, compare_partitions
from src.clustering.experiments import sha256


class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rfm = pd.read_csv("data/processed/customer_rfm.csv", dtype={"CustomerID": "string"})
        cls.assignments = pd.read_csv(
            "data/processed/clustering_assignments.csv", dtype={"CustomerID": "string"}
        )

    def test_export_matches_selected_config(self):
        config = json.loads(
            Path("results/metrics/clustering_selection.json").read_text(encoding="utf-8")
        )
        actual = pd.read_csv(config["output"], dtype={"CustomerID": "string"})
        expected = self.assignments.loc[
            self.assignments.config_id == SELECTED, ["CustomerID", "cluster"]
        ]
        pd.testing.assert_frame_equal(
            actual, expected.sort_values("CustomerID").reset_index(drop=True)
        )
        self.assertEqual(set(actual.CustomerID), set(self.rfm.CustomerID))
        self.assertFalse(actual.CustomerID.duplicated().any())
        self.assertFalse(actual.isna().any().any())
        self.assertEqual(sha256(config["output"]), config["output_sha256"])
        for path, digest in config["input_sha256"].items():
            self.assertEqual(sha256(path), digest)

    def test_comparison_is_invariant_to_label_permutation(self):
        aligned, _, _, _ = compare_partitions(self.rfm, self.assignments)
        flipped = self.assignments.copy()
        mask = flipped.config_id == ALTERNATIVE
        flipped.loc[mask, "cluster"] = 1 - flipped.loc[mask, "cluster"]
        other, _, _, _ = compare_partitions(self.rfm, flipped)
        pd.testing.assert_series_equal(aligned.agreement, other.agreement)
        self.assertEqual(int((aligned.agreement == "disagree").sum()), 551)

    def test_final_profile_totals(self):
        profiles = pd.read_csv("results/metrics/clustering_final_comparison_profiles.csv")
        for _, group in profiles.groupby("config_id"):
            self.assertEqual(group.customers.sum(), len(self.rfm))
            self.assertAlmostEqual(group.customer_share.sum(), 1)
            self.assertAlmostEqual(group.monetary_share.sum(), 1)
            np.testing.assert_allclose(
                group.monetary_total.sum(), self.rfm.Monetary.sum(), rtol=1e-10
            )


if __name__ == "__main__":
    unittest.main()
