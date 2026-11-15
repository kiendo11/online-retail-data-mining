"""Integration checks against actual local data; no substitute dataset."""

import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from src.data.preprocessing import load_raw, clean_transactions, validate_clean, normalize


class ProcessingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = load_raw(Path("data/raw/Online_Retail.csv"))
        cls.clean, cls.audit, cls.excluded = clean_transactions(cls.raw)

    def test_contract_and_accounting(self):
        self.assertTrue(validate_clean(self.clean))
        self.assertEqual(len(self.raw), len(self.clean) + len(self.excluded))
        self.assertEqual(self.audit.removed.sum(), len(self.excluded))
        self.assertTrue((self.audit.before - self.audit.removed == self.audit.after).all())
        self.assertTrue(
            (self.audit.before.iloc[1:].to_numpy() == self.audit.after.iloc[:-1].to_numpy()).all()
        )
        self.assertFalse(self.excluded.SourceRow.duplicated().any())

    def test_missing_ids_retained_and_extremes_unchanged(self):
        n = normalize(self.raw)
        eligible = n[(n.Quantity > 0) & (n.UnitPrice > 0) & ~n.InvoiceNo.str.startswith("C")]
        from src.data.preprocessing import NON_PRODUCT

        eligible = eligible[~eligible.StockCode.isin(NON_PRODUCT)].drop_duplicates(
            subset=list(self.raw.columns)
        )
        self.assertGreater(self.clean.CustomerID.isna().sum(), 0)
        self.assertEqual(self.clean.CustomerID.isna().sum(), eligible.CustomerID.isna().sum())
        self.assertEqual(self.clean.Quantity.max(), eligible.Quantity.max())
        self.assertEqual(self.clean.LineAmount.max(), eligible.LineAmount.max())

    def test_repeatable_and_source_linkage(self):
        again, audit, _ = clean_transactions(self.raw)
        pd.testing.assert_frame_equal(self.clean, again)
        self.assertEqual(self.clean.InvoiceNo.nunique(), self.clean.groupby("InvoiceNo").ngroups)
        source = normalize(self.raw).drop_duplicates(subset=list(self.raw.columns))
        self.assertTrue(
            self.clean.merge(source, on=list(self.clean.columns), how="left", indicator=True)[
                "_merge"
            ]
            .eq("both")
            .all()
        )

    def test_export_roundtrip(self):
        exported = pd.read_csv(
            "data/processed/cleaned_transactions.csv",
            dtype={
                c: "string"
                for c in ["InvoiceNo", "StockCode", "CustomerID", "Description", "Country"]
            },
            parse_dates=["InvoiceDate"],
        )
        self.assertTrue(validate_clean(exported))
        pd.testing.assert_frame_equal(self.clean, exported, check_dtype=False, check_exact=False)


if __name__ == "__main__":
    unittest.main()
