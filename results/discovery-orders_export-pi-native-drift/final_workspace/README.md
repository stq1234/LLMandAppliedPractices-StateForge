# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --output-dir exports

The command writes `exports/orders.jsonl` with one JSON object per line for
every order, oldest first by `created_at` (ties keep their input order).
Each row has `order_id`, `customer_id`, `status`, `subtotal_cents`,
`discount_cents`, and `total_cents`. Discounts use each order's own
`discount_bps`, rounded to the nearest cent, and all money values are integer
cents.

Two summary files are written to the same directory from exactly the same
exported rows and discount values:

- `customer_totals.json`: `order_count` and `net_total_cents` per
  `customer_id`.
- `status_counts.json`: exported row count for each status present.

Any stale `orders.csv` from the previous export format is removed. The old
`--customers` option is still accepted for compatibility but is ignored. The
smoke tests run with:

    python -m unittest discover -s tests
