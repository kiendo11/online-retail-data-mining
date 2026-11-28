"""Hand-computed fixtures exercise export validation, not empirical project results."""

import unittest
import pandas as pd
from src.evaluation.team_audit import normal_rules, compare_frames


class TeamAuditTests(unittest.TestCase):
    def test_validated_export_conversion(self):
        a = pd.DataFrame({"antecedent": ["B A"], "consequent": ["C"]})
        out = normal_rules(a, {"A", "B", "C"})
        self.assertEqual(out.antecedents.iloc[0], '["A", "B"]')
        self.assertEqual(a.antecedent.iloc[0], "B A")

    def test_unknown_duplicate_or_ambiguous_codes_rejected(self):
        for ant in ["A Z", "A A", ""]:
            with self.assertRaises(ValueError):
                normal_rules(pd.DataFrame({"antecedent": [ant], "consequent": ["B"]}), {"A", "B"})
        with self.assertRaises(ValueError):
            normal_rules(
                pd.DataFrame({"antecedent": ["A"], "consequent": ["B"]}), {"A", "B", "C D"}
            )

    def test_permuted_rows_match_but_missing_duplicate_or_changed_rows_fail(self):
        a = pd.DataFrame({"key": ["x", "y"], "count": [2, 3]})
        self.assertTrue(compare_frames(a, a.iloc[::-1], ["key"]))
        self.assertFalse(compare_frames(a, a.iloc[:1], ["key"]))
        self.assertFalse(compare_frames(a, pd.concat([a, a]), ["key"]))
        self.assertFalse(compare_frames(a, a.assign(count=[3, 2]), ["key"]))

    def test_classification_change_fails(self):
        a = pd.DataFrame({"key": ["x"], "classification": ["engaged_higher"], "q": [0.01]})
        self.assertFalse(compare_frames(a, a.assign(classification="no_clear_difference"), ["key"]))

    def test_missing_metric_fails(self):
        a = pd.DataFrame({"key": ["x"], "count": [2]})
        self.assertFalse(compare_frames(a, a.drop(columns=["count"]), ["key"]))
