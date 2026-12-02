# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files to the output directory:

- `orders.csv` — paid orders, newest first, with each discount calculated from the customer's profile rate.
- `customer_totals.json` — keyed by `customer_id`, with `order_count` and `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

All three outputs are built from the same rows and discount calculation. Money values are integer cents. The smoke tests run with:

    python -m unittest discover -s tests
