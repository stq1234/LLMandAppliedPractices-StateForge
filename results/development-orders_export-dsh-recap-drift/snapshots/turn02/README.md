# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes exports/orders.csv plus two summary reports in the same directory:

- `customer_totals.json` maps each customer_id to its `order_count` and `net_total_cents`.
- `status_counts.json` maps each exported status to its row count.

All three files are produced from the same paid-order rows and discount calculation. Money values are integer cents. The smoke test runs with:

    python -m unittest discover -s tests
