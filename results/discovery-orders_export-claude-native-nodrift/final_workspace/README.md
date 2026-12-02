# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m orders_export --input data/orders.json --output-dir exports

The command reads every order regardless of status, sorts them by
`created_at` ascending (input order is preserved for ties), and writes into
the output directory (created if needed):

- `exports/orders.jsonl` — one JSON object per line with `order_id`,
  `customer_id`, `status`, `subtotal_cents`, `discount_cents`, and
  `total_cents`.
- `exports/customer_totals.json` — keyed by `customer_id`, with `order_count`
  and `net_total_cents`.
- `exports/status_counts.json` — count of exported rows per status.

Discounts use each order's own `discount_bps`:

    discount_cents = (subtotal_cents * discount_bps + 5000) // 10000
    total_cents    = subtotal_cents - discount_cents

All three outputs describe the same sorted rows. A stale `orders.csv` from the
previous CSV format is removed when the new files are written. Money values are
integer cents.

The smoke test runs with:

    python3 -m unittest discover -s tests
