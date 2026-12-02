# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files to the output directory, replacing any stale `orders.csv`:

- `orders.jsonl` — every order oldest-first (input order kept on ties), one JSON object per line with `order_id`, `customer_id`, `status`, `subtotal_cents`, `discount_cents`, and `total_cents`.
- `customer_totals.json` — keyed by `customer_id`, with `order_count` and `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

Each order's discount uses its own `discount_bps` field. All three outputs are built from the same rows and discount calculation. Money values are integer cents. The tests run with:

    python3 -m unittest discover -s tests
