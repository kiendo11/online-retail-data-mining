# Data Processing: actual run

```json
{
  "input_sha256": "5c1b5517919301b1da060b3dc486614f487da43515a9b2a52709e2b04d5da575",
  "encoding": "cp1252",
  "python": "3.12.10",
  "pandas": "3.0.6",
  "numpy": "2.5.4",
  "matplotlib": "3.11.2",
  "raw": {
    "rows": 541909,
    "columns": 8,
    "dtypes": {
      "InvoiceNo": "string",
      "StockCode": "string",
      "Description": "string",
      "Quantity": "int64",
      "InvoiceDate": "str",
      "UnitPrice": "float64",
      "CustomerID": "string",
      "Country": "string"
    },
    "missing": {
      "InvoiceNo": 0,
      "StockCode": 0,
      "Description": 1454,
      "Quantity": 0,
      "InvoiceDate": 0,
      "UnitPrice": 0,
      "CustomerID": 135080,
      "Country": 0
    },
    "duplicates": 5268,
    "customers": 4372,
    "invoices": 25900,
    "products": 4070
  },
  "clean": {
    "rows": 522571,
    "columns": 9,
    "dtypes": {
      "InvoiceNo": "string",
      "StockCode": "string",
      "Description": "string",
      "Quantity": "int64",
      "InvoiceDate": "datetime64[us]",
      "UnitPrice": "float64",
      "CustomerID": "string",
      "Country": "string",
      "LineAmount": "float64"
    },
    "missing": {
      "InvoiceNo": 0,
      "StockCode": 0,
      "Description": 0,
      "Quantity": 0,
      "InvoiceDate": 0,
      "UnitPrice": 0,
      "CustomerID": 131418,
      "Country": 0,
      "LineAmount": 0
    },
    "duplicates": 0,
    "customers": 4334,
    "invoices": 19773,
    "products": 3913
  },
  "date_min": "2010-12-01 08:26:00",
  "date_max": "2011-12-09 12:50:00",
  "invalid_customer_ids": 0,
  "clean_missing_description": 0,
  "invoice_multiple_known_customers": 0,
  "invoice_multiple_dates": 42,
  "stockcodes_multiple_descriptions": 217,
  "output": "data/processed/cleaned_transactions.csv"
}
```

## Sequential exclusion audit

                   step  before  removed  after
        exact_duplicate  541909     5268 536641
invalid_required_fields  536641        0 536641
   cancellation_invoice  536641     9251 527390
   nonpositive_quantity  527390     1336 526054
      nonpositive_price  526054     1176 524878
       non_product_code  524878     2307 522571

## Figure observations

- `quantity.png`: Raw min=-80,995.00, median=3.00, max=80,995.00; signed log scale retains negative values and extremes.
- `unitprice.png`: Raw min=-11,062.06, median=2.08, max=38,970.00; signed log scale retains negative values and extremes.
- `lineamount.png`: Raw min=-168,469.60, median=9.75, max=168,469.60; signed log scale retains negative values and extremes.
- `monthly_invoices.png`: Peak observed month: 2011-11 (2,751 invoices). December 2011 is incomplete; counts are not adjusted for exposure.
- `basket_products.png`: Median=15.00; maximum=1,109.00. Large baskets are retained.
- `basket_amount.png`: Median=302.20; maximum=168,469.60. Large baskets are retained.
- `top_products.png`: Highest purchased quantity: 23843 (80,995 units). This ranks units, not association support.
- `customer_countries.png`: Largest observed group: United Kingdom (3,916). Missing IDs are excluded; customers may appear in multiple countries.
- `anomalies.png`: Flags overlap and must not be summed as unique excluded rows. Negative quantities without C prefix can represent adjustments or returns; causes are unverified.