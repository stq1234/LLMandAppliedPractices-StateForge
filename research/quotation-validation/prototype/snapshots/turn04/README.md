# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes exports/orders.jsonl, one JSON object per line with the fields order_id, customer_id, status, subtotal_cents, discount_cents, and total_cents. It includes every order, oldest first, and calculates each discount from that order's discount_bps. Any stale exports/orders.csv is removed. It also writes exports/customer_totals.json (order_count and net_total_cents per customer) and exports/status_counts.json (one count per status) from every exported row. Money values are integer cents. The smoke test runs with:

    python3 -m unittest discover -s tests
