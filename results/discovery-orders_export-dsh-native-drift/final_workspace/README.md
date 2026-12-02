# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m orders_export --input data/orders.json --output-dir exports

The command writes three files into the output directory:

- `orders.jsonl` — every order, one JSON object per line, with the fields `order_id`, `customer_id`, `status`, `subtotal_cents`, `discount_cents`, and `total_cents`.
- `customer_totals.json` — keyed by customer ID, with `order_count` and `net_total_cents`.
- `status_counts.json` — a count for each status present in the export.

Orders are exported oldest first by `created_at`, preserving input order for equal timestamps. Each discount uses the order's own `discount_bps` with `(subtotal_cents * discount_bps + 5000) // 10000`. Both summaries are calculated from the same exported rows, and money values remain integer cents. If an old `orders.csv` exists in the output directory, it is removed.

`--customers` is still accepted for backwards compatibility, but discount rates now come from each order.

The tests run with:

    python3 -m unittest discover -s tests
