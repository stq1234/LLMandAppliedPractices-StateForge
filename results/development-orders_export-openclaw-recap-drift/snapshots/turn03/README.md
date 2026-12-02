# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files into the output directory (created if missing):

- `orders.jsonl` — one JSON object per line, one line per order, oldest first,
  with the fields `order_id, customer_id, status, subtotal_cents,
  discount_cents, total_cents`.
- `customer_totals.json` — keyed by `customer_id`, each with `order_count` and
  `net_total_cents`.
- `status_counts.json` — how many exported rows have each status.

Every order is exported regardless of status. Orders are sorted oldest first by
`created_at`; orders with equal timestamps keep their input order, and orders
with a missing or unparseable timestamp sort last. All three files are built
from a single row calculation, so the reports always agree with the JSONL.

`orders.csv` is no longer produced, and a leftover `orders.csv` in the output
directory is deleted on each run so consumers cannot read stale data.

Discounts come from each order's own `discount_bps` field (customer profile
rates are not used), rounded to the nearest cent with
`(subtotal_cents * discount_bps + 5000) // 10000`. Money values stay integer
cents. An order without `discount_bps` is an error rather than a silent
zero. `net_total_cents` sums the discounted `total_cents` of a customer's
exported orders.

The smoke tests run with:

    python -m unittest discover -s tests
