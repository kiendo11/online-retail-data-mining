"""Audit saved experimental results against actual local RFM and assignments."""

import unittest

import numpy as np
import pandas as pd
from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score
from threadpoolctl import threadpool_limits

from src.clustering.experiments import load_inputs, FEATURES


class ExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rfm, cls.tables, _ = load_inputs()
        cls.metrics = pd.read_csv("results/metrics/clustering_experiments.csv")
        cls.profiles = pd.read_csv("results/metrics/clustering_cluster_profiles.csv")
        cls.assignments = pd.read_csv(
            "data/processed/clustering_assignments.csv", dtype={"CustomerID": "string"}
        )

    def test_complete_grid_and_customer_coverage(self):
        expected = {
            (variant, algorithm, k)
            for variant in self.tables
            for algorithm in ["kmeans", "agglomerative"]
            for k in range(2, 9)
        }
        self.assertEqual(
            set(self.metrics[["variant", "algorithm", "k"]].itertuples(index=False, name=None)),
            expected,
        )
        self.assertEqual(len(self.metrics), 28)
        self.assertFalse(self.assignments.duplicated(["config_id", "CustomerID"]).any())
        self.assertEqual(set(self.assignments.config_id), set(self.metrics.config_id))
        for row in self.metrics.itertuples():
            group = self.assignments[self.assignments.config_id == row.config_id]
            self.assertEqual(set(group.CustomerID), set(self.rfm.CustomerID))
            self.assertEqual(group.cluster.nunique(), row.k)
            self.assertEqual(len(group), len(self.rfm))
            profile = self.profiles[self.profiles.config_id == row.config_id]
            self.assertEqual(profile.customers.sum(), len(self.rfm))
            self.assertAlmostEqual(profile.customer_share.sum(), 1)
            self.assertEqual(profile.customers.min(), row.min_cluster_size)

    def test_profiles_match_customer_rfm(self):
        joined = self.assignments.merge(self.rfm, on="CustomerID", validate="many_to_one")
        expected = joined.groupby(["config_id", "cluster"])[FEATURES].agg(["mean", "median"])
        expected.columns = ["_".join(column) for column in expected.columns]
        actual = self.profiles.set_index(["config_id", "cluster"])[expected.columns]
        pd.testing.assert_frame_equal(actual.sort_index(), expected.sort_index(), check_exact=False)

    def test_saved_metrics_match_assignments(self):
        # Recalculate one representative configuration in each feature space.
        with threadpool_limits(limits=1):
            for variant, table in self.tables.items():
                row = self.metrics[
                    (self.metrics.variant == variant)
                    & (self.metrics.algorithm == "kmeans")
                    & (self.metrics.k == 3)
                ].iloc[0]
                labels = (
                    self.assignments[self.assignments.config_id == row.config_id]
                    .set_index("CustomerID")
                    .loc[table.CustomerID, "cluster"]
                    .to_numpy()
                )
                values = table[FEATURES].to_numpy()
                expected = [
                    silhouette_score(values, labels),
                    davies_bouldin_score(values, labels),
                    calinski_harabasz_score(values, labels),
                ]
                np.testing.assert_allclose(
                    row[["silhouette", "davies_bouldin", "calinski_harabasz"]].to_numpy(
                        dtype=float
                    ),
                    expected,
                    rtol=1e-10,
                )


if __name__ == "__main__":
    unittest.main()
