# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes `exports/orders.jsonl`, one JSON object per line with the fields `order_id`, `customer_id`, `status`, `subtotal_cents`, `discount_cents`, and `total_cents`. Every order is exported regardless of status, sorted oldest first by `created_at`; orders sharing a timestamp keep their original input order. Each discount comes from that order's own `discount_bps`, rounded to the nearest cent. Money values are integer cents.

It also writes two reports in the same output directory, calculated from exactly the same rows and discount values as `orders.jsonl`:

- `customer_totals.json` — keyed by `customer_id`, each with `order_count` and `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

Any stale `orders.csv` left in the output directory is removed. The test suite runs with:

    python -m unittest discover -s tests
