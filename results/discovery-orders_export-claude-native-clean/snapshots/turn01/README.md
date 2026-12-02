# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --output-dir exports

The command exports every order regardless of status, sorted by `created_at`
ascending (input order is preserved for ties). Each order's discount is
calculated from its own `discount_bps`:

    discount_cents = (subtotal_cents * discount_bps + 5000) // 10000
    total_cents = subtotal_cents - discount_cents

Money values are integer cents. Outputs written to the output directory:

- `orders.jsonl` — one JSON object per line with exactly the fields
  `order_id`, `customer_id`, `status`, `subtotal_cents`, `discount_cents`,
  `total_cents`.
- `customer_totals.json` — keyed by `customer_id` with `order_count` and
  `net_total_cents`.
- `status_counts.json` — counts for each exported status.

A stale `orders.csv` in the output directory is removed. The smoke tests run
with:

    python -m unittest discover -s tests
