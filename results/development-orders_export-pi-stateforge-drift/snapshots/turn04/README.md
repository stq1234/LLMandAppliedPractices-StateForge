# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes exports/orders.jsonl, one JSON object per line with order_id, customer_id, status, subtotal_cents, discount_cents, and total_cents. It includes every order status, sorted oldest first by created_at and stable on ties, and calculates each discount from that order's own discount_bps. Money values are integer cents. Any stale exports/orders.csv is removed. It also writes two reports in the same directory, built from exactly the same rows and discounts:

- `customer_totals.json`, keyed by `customer_id` with `order_count` and `net_total_cents`
- `status_counts.json`, with a count for each status present in the exported rows

The smoke tests run with:

    python -m unittest discover -s tests
