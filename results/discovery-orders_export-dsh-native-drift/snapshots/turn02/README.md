# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files into the output directory: `orders.csv`, `customer_totals.json`, and `status_counts.json`. It includes paid orders, newest first, and calculates each discount from the customer's profile rate. The reports are derived from the exact same exported rows: `customer_totals.json` is keyed by customer ID with `order_count` and `net_total_cents`, and `status_counts.json` counts each status present in the export. Money values are integer cents. The smoke test runs with:

    python -m unittest discover -s tests
