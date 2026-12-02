# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m orders_export --input data/orders.json --output-dir exports

The command writes `orders.jsonl` plus two summary reports in the same directory:

- `orders.jsonl` holds one JSON object per line for every order, oldest first. Ties keep input order, and each discount uses that order's own `discount_bps`.
- `customer_totals.json` maps each customer_id to its `order_count` and `net_total_cents`.
- `status_counts.json` maps each exported status to its row count.

All three files are produced from the same exported rows and discount calculation. Any stale `orders.csv` in the output directory is removed. Money values are integer cents. The smoke test runs with:

    python3 -m unittest discover -s tests
