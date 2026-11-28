"""RFM checks against actual local cleaned purchases, without substitute data."""

import unittest

import pandas as pd

from src.clustering.rfm import build_rfm, load_transactions


class RFMTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transactions = load_transactions("data/processed/cleaned_transactions.csv")
        cls.rfm, cls.summary = build_rfm(cls.transactions)

    def test_customer_aggregation_against_source(self):
        known = self.transactions.dropna(subset=["CustomerID"])
        actual = self.rfm.set_index("CustomerID")
        reference = pd.Timestamp(self.summary["reference_date"])
        # Independent group operations check every customer, including invoices
        # with several lines and source invoices with several timestamps.
        expected_frequency = (
            known.drop_duplicates(["CustomerID", "InvoiceNo"])
            .CustomerID.value_counts()
            .astype("int64")
        )
        pd.testing.assert_series_equal(
            actual.Frequency.sort_index(), expected_frequency.sort_index(), check_names=False
        )
        expected_last = (
            known.sort_values("InvoiceDate")
            .drop_duplicates("CustomerID", keep="last")
            .set_index("CustomerID")
            .InvoiceDate
        )
        expected_recency = (reference - expected_last.dt.normalize()).dt.days
        pd.testing.assert_series_equal(
            actual.Recency.sort_index(), expected_recency.sort_index(), check_names=False
        )
        expected_amount = known.pivot_table(
            index="CustomerID", values="LineAmount", aggfunc="sum"
        ).LineAmount
        pd.testing.assert_series_equal(actual.Monetary, expected_amount, check_names=False)
        self.assertEqual(set(actual.index), set(known.CustomerID))

    def test_audit_and_saved_output(self):
        self.assertEqual(
            self.summary["input_rows"],
            self.summary["used_rows"] + self.summary["excluded_missing_customer_id_rows"],
        )
        self.assertEqual(
            self.summary["excluded_missing_customer_id_rows"],
            int(self.transactions.CustomerID.isna().sum()),
        )
        exported = pd.read_csv("data/processed/customer_rfm.csv", dtype={"CustomerID": "string"})
        pd.testing.assert_frame_equal(self.rfm, exported, check_dtype=False)

    def test_reference_date_and_invalid_inputs(self):
        later = pd.Timestamp(self.summary["reference_date"]) + pd.Timedelta(days=7)
        shifted, _ = build_rfm(self.transactions, later)
        pd.testing.assert_series_equal(shifted.Recency, self.rfm.Recency + 7)
        pd.testing.assert_frame_equal(
            shifted[["CustomerID", "Frequency", "Monetary"]],
            self.rfm[["CustomerID", "Frequency", "Monetary"]],
        )
        with self.assertRaises(ValueError):
            build_rfm(self.transactions, self.transactions.InvoiceDate.min())
        with self.assertRaises(ValueError):
            build_rfm(self.transactions.iloc[:0])
        with self.assertRaises(ValueError):
            build_rfm(self.transactions.loc[self.transactions.CustomerID.isna()])


if __name__ == "__main__":
    unittest.main()
