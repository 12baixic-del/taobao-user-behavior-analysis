# Taobao User Behavior Analysis

A shopper views item A, favorites item B, then buys item A. That sequence counts in the user-level funnel. The same-item funnel requires a favorite or an add-to-cart event for A. This project calculates both so the denominator and the meaning of conversion stay visible.

The DuckDB pipeline filters to the observation window in China Standard Time, writes daily Parquet partitions, deduplicates events and aggregates the results. A separate Pandas script checks daily and window-wide counts. The logs lack order IDs, and events with the same timestamp do not establish an order. Retention starts from the first observed activity.

## Try it with synthetic events

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p test_portfolio.py -v
```

The tests cover actions across different items, equal timestamps and follow-up days beyond the observation window. The source dataset and derived results stay local.

[Local reproduction](../README.md) · [Metric definitions](../sql/README.md) · [Data source and terms](../data/README.md)
