# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m orders_export --input data/orders.json --output-dir exports

The command exports every order, regardless of status, in ascending
`created_at` order (input order breaks ties). Each order's discount is
calculated from that order's own `discount_bps` using nearest-cent rounding,
and `total_cents` is `subtotal_cents - discount_cents`.

It writes:

- `exports/orders.jsonl` - one JSON object per line with the fields
  `order_id`, `customer_id`, `status`, `subtotal_cents`, `discount_cents`,
  and `total_cents`.
- `exports/customer_totals.json` - keyed by `customer_id`, with
  `order_count` and `net_total_cents`.
- `exports/status_counts.json` - counts for each exported status.

Money values are integer cents. A stale `exports/orders.csv` is removed when
the new outputs are written. The smoke test runs with:

    python3 -m unittest discover -s tests
