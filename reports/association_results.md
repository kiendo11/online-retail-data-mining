# Association Rule Mining: actual run

```json
{
  "input_sha256": "2ac81de9f7512e98346a3157c7e86f7f413bbb275e1464a67cc62745bac8d10b",
  "python": "3.13.7",
  "pandas": "2.3.3",
  "numpy": "2.5.4",
  "n_baskets": 19773,
  "n_items": 3913,
  "supports": [
    0.003,
    0.005,
    0.0075,
    0.01,
    0.015,
    0.02,
    0.03
  ],
  "confidences": [
    0.3,
    0.4,
    0.5,
    0.6,
    0.7
  ],
  "repeats": 3,
  "reference": {
    "min_support": 0.01,
    "min_confidence": 0.5,
    "min_lift": 1.0
  },
  "reference_itemsets": 2007,
  "reference_rules": 882,
  "reference_same_stem_share": 0.0329,
  "all_identical": true,
  "all_recounts_ok": true,
  "classic_budget_seconds": 300,
  "classic_unfinished_supports": []
}
```

## Benchmark (median seconds; peak tracemalloc MB)

 min_support  seconds_Apriori (bitmap)  seconds_Apriori (classic)  seconds_FP-Growth  peak_mb_Apriori (bitmap)  peak_mb_Apriori (classic)  peak_mb_FP-Growth  itemsets
      0.0030                      6.82                      68.91              25.09                    288.75                        NaN             173.15    174563
      0.0050                      1.54                      12.60               6.95                     43.88                     166.43             148.22     17080
      0.0075                      0.97                       6.76               4.02                     17.20                      82.94             109.95      4506
      0.0100                      0.49                       3.51               2.77                     11.70                      52.15              86.63      2007
      0.0150                      0.28                       0.88               1.63                      9.30                      18.51              60.50       757
      0.0200                      0.20                       0.40               0.85                      8.80                       8.42              43.52       389
      0.0300                      0.16                       0.12               0.36                      8.56                       1.37              22.36       142

## Basket-definition sensitivity at the reference setting

            variant  n_baskets  itemsets  rules  min_support  min_confidence  min_lift  rule_jaccard_vs_all_invoices
       all_invoices      19773      2007    882         0.01             0.5       1.0                      1.000000
   at_least_2_items      18273      2493   1234         0.01             0.5       1.0                      0.714749
known_customer_only      18402      1041    325         0.01             0.5       1.0                      0.347098

## Figure observations

- `association_runtime.png`: Fastest implementation per tested support: Apriori (bitmap) at 6 of 7, Apriori (classic) at 1 of 7. These timings belong to specific implementations (bitmap counting, pure-Python FP-tree, per-basket scan), not to the algorithms in general.
- `association_memory.png`: tracemalloc counts Python allocations only; the bitmap index and the FP-tree are included. Memory of the classic scan is measured only where its run took under 15 s.
- `association_itemsets.png`: 142 itemsets at 3.0% up to 174,563 at 0.3%. Every algorithm that finished returned the same itemsets and counts at every tested support.
- `association_rules_heatmap.png`: rule count falls as either threshold rises; largest cell is 526,056 rules (support 0.3%, confidence 0.3). Counts include rules with lift <= 1; see rule_counts.csv for the lift > 1 column.
