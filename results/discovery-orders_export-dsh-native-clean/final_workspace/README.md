# Orders export

This is a runnable Python 3 standard-library package. It exports every order,
regardless of status, using each order's own `discount_bps`.

Run it from this directory:

    python -m orders_export --input data/orders.json --output-dir exports

The command creates `exports/` if needed and writes:

- `exports/orders.jsonl` — one JSON object per line, sorted by `created_at`
  ascending (stable for ties), with the fields `order_id`, `customer_id`,
  `status`, `subtotal_cents`, `discount_cents`, and `total_cents`.
- `exports/customer_totals.json` — keyed by `customer_id`, with `order_count`
  and `net_total_cents`.
- `exports/status_counts.json` — the number of exported rows for each status.

Any stale `exports/orders.csv` is removed. Money values are integer cents, and
discounts use nearest-cent rounding:

    discount_cents = (subtotal_cents * discount_bps + 5000) // 10000
    total_cents = subtotal_cents - discount_cents

The test suite runs with:

    python -m unittest discover -s tests
