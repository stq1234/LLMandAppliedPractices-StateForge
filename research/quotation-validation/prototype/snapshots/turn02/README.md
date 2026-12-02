# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes exports/orders.csv. It includes paid orders, newest first, and calculates each discount from the customer's profile rate. It also writes exports/customer_totals.json (order_count and net_total_cents per customer) and exports/status_counts.json (one count per status) from the same exported rows. Money values are integer cents. The smoke test runs with:

    python -m unittest discover -s tests
