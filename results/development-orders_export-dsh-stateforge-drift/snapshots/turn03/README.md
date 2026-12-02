# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes `exports/orders.jsonl`, plus `customer_totals.json` and
`status_counts.json` in the same output directory. The JSON Lines file includes
every order status, sorted oldest first by `created_at` with input order kept on
ties. Each discount is calculated from the order's own `discount_bps`. Money
values are integer cents. Any stale `orders.csv` in the output directory is
removed.

`customer_totals.json` is keyed by `customer_id`; each entry has `order_count`
and `net_total_cents`. `status_counts.json` counts each status present in the
exported rows. Both reports are built from exactly the same rows and computed
totals as the JSON Lines export. The smoke test runs with:

    python -m unittest discover -s tests
