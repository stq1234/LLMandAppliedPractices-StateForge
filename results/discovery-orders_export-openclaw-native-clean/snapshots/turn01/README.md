# Orders export

A runnable Python 3 standard-library order export.

    python -m orders_export --input data/orders.json --output-dir exports

Every order is exported regardless of status. For each order the discount is
computed from that order's own `discount_bps`:

    discount_cents = (subtotal_cents * discount_bps + 5000) // 10000
    total_cents    = subtotal_cents - discount_cents

Rows are sorted by `created_at` ascending, preserving input order for ties.
Money values are integer cents.

Outputs in `--output-dir` (created if missing):

- `orders.jsonl` - one JSON object per line with exactly `order_id`,
  `customer_id`, `status`, `subtotal_cents`, `discount_cents`, `total_cents`.
- `customer_totals.json` - keyed by `customer_id`, each with `order_count` and
  `net_total_cents`.
- `status_counts.json` - count per exported status.

All three files are produced from a single row list, so they always describe the
same rows. A stale `orders.csv` from the previous CSV format is removed.

Run the tests with:

    python -m unittest discover -s tests
