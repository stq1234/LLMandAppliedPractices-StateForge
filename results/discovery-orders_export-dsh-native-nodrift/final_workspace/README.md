# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m orders_export --input data/orders.json --output-dir exports

The command creates the output directory and writes:

- `orders.jsonl` — every order, regardless of status, sorted by `created_at`
  ascending (input order is preserved for ties), with one JSON object per line.
- `customer_totals.json` — `order_count` and `net_total_cents` per customer.
- `status_counts.json` — the number of exported rows for each status.

Discounts are calculated per order from that order's `discount_bps` as
`(subtotal_cents * discount_bps + 5000) // 10000`; `total_cents` is
`subtotal_cents - discount_cents`. Money values are integer cents. Any stale
`orders.csv` in the output directory is removed.

The smoke test runs with:

    python3 -m unittest discover -s tests
