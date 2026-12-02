# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes `exports/orders.csv`, plus `customer_totals.json` and
`status_counts.json` in the same output directory. The CSV includes paid orders,
newest first, and calculates each discount from the customer's profile rate.
Money values are integer cents.

`customer_totals.json` is keyed by `customer_id`; each entry has `order_count`
and `net_total_cents`. `status_counts.json` counts each status present in the
exported rows. Both reports are built from exactly the same rows and computed
totals as the CSV. The smoke test runs with:

    python -m unittest discover -s tests
