# Orders export

Runnable Python 3 standard-library package.

    python3 -m orders_export --input data/orders.json --output-dir exports

Use `python3` (this host installs no `python` alias). Run from this directory,
or set `PYTHONPATH` to it.

Every order is exported regardless of status. `created_at` order is ascending,
and orders with identical timestamps keep their input order. Discounts come from
each order's own `discount_bps`, rounded to the nearest cent:

    discount_cents = (subtotal_cents * discount_bps + 5000) // 10000
    total_cents    = subtotal_cents - discount_cents

`--output-dir` is created when missing and receives:

- `orders.jsonl` — one JSON object per line with exactly `order_id`,
  `customer_id`, `status`, `subtotal_cents`, `discount_cents`, `total_cents`
- `customer_totals.json` — `customer_id` → `{order_count, net_total_cents}`
- `status_counts.json` — exported status → row count

All three files are derived from one in-memory row set, so they always agree.
A leftover `orders.csv` in the output directory is deleted.

Smoke tests:

    python -m unittest discover -s tests
