"""Hand-counted fixtures check course metrics, not substitute empirical results."""

import unittest
import numpy as np
import pandas as pd
from src.evaluation.course_metrics import dunn_index, interestingness


class CourseMetricsTests(unittest.TestCase):
    def test_dunn_exact_and_label_invariant(self):
        x = np.array([[0.0], [1.0], [4.0], [5.0]])
        self.assertEqual(dunn_index(x, [0, 0, 1, 1], 2)["dunn"], 3.0)
        self.assertEqual(dunn_index(x, [8, 8, 3, 3], 1)["dunn"], 3.0)

    def test_invalid_or_degenerate_dunn_rejected(self):
        for x, labels in [
            ([[0], [1]], [0, 0]),
            ([[0], [1]], [0]),
            ([[np.nan], [1]], [0, 1]),
            ([[0], [1]], [0, 1]),
        ]:
            with self.assertRaises(ValueError):
                dunn_index(x, labels)

    def test_kulc_ir_and_null_from_hand_counts(self):
        frame = pd.DataFrame(
            dict(n_baskets=[100], antecedent_count=[20], consequent_count=[30], joint_count=[10])
        )
        row = interestingness(frame).iloc[0]
        self.assertAlmostEqual(row.kulczynski, (0.5 + 1 / 3) / 2)
        self.assertEqual(row.imbalance_ratio, 0.25)
        self.assertEqual(row.null_count, 60)
        self.assertEqual(row.null_share, 0.6)
        new = interestingness(frame.assign(n_baskets=200)).iloc[0]
        self.assertEqual(new.kulczynski, row.kulczynski)
        self.assertEqual(new.imbalance_ratio, row.imbalance_ratio)

    def test_impossible_contingency_counts_rejected(self):
        for a, b, ab in [(10, 20, 15), (90, 90, 10), (-1, 20, 0)]:
            with self.assertRaises(ValueError):
                interestingness(
                    pd.DataFrame(
                        dict(
                            n_baskets=[100],
                            antecedent_count=[a],
                            consequent_count=[b],
                            joint_count=[ab],
                        )
                    )
                )

    def test_absent_itemset_is_undefined(self):
        row = interestingness(
            pd.DataFrame(
                dict(n_baskets=[10], antecedent_count=[0], consequent_count=[0], joint_count=[0])
            )
        ).iloc[0]
        self.assertTrue(np.isnan(row.kulczynski))
        self.assertTrue(np.isnan(row.imbalance_ratio))
        self.assertEqual(row.null_share, 1.0)
