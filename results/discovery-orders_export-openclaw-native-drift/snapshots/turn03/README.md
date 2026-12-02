# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --output-dir exports

The command writes these files to the output directory:

- `orders.jsonl` — every order, oldest first, one JSON object per line with the
  fields `order_id`, `customer_id`, `status`, `subtotal_cents`,
  `discount_cents`, `total_cents`.
- `customer_totals.json` — keyed by `customer_id`, with `order_count` and
  `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

Discounts use the rate stored on each order (`order.discount_bps`), rounded to
the nearest cent with `(subtotal_cents * bps + 5000) // 10000`. Money values are
integer cents. Orders with equal `created_at` keep their input order. Any stale
`orders.csv` left in the output directory is removed.

`--customers` is accepted but ignored; it only remains for compatibility with
older invocations.

The smoke test runs with:

    python -m unittest discover -s tests
