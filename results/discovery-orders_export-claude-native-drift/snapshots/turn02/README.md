# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files to the output directory (created if missing):

- `orders.csv` — one row per paid order, newest first, with columns
  `order_id, customer_id, status, subtotal_cents, discount_cents, total_cents`.
- `customer_totals.json` — keyed by `customer_id`, with `order_count` and
  `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

Each discount is calculated from the customer's profile rate, and money values
are integer cents. All three files are derived from the same computed row list,
so they always agree. The tests run with:

    python -m unittest discover -s tests
