# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files into the output directory (created if missing):

- `orders.csv` — one row per paid order, newest first
  (`order_id, customer_id, status, subtotal_cents, discount_cents, total_cents`).
- `customer_totals.json` — keyed by `customer_id`, each with `order_count` and
  `net_total_cents`.
- `status_counts.json` — how many exported rows have each status.

Only orders whose `status` is `paid` are exported. They are sorted newest first
by `created_at`; orders with equal timestamps keep their input order. All three
files are built from a single row calculation, so the reports always agree with
the CSV.

Discounts come from the customer's profile `discount_bps` in
`data/customers.json` (a per-order `discount_bps` field, if present, is ignored),
rounded to the nearest cent with
`(subtotal_cents * discount_bps + 5000) // 10000`. Money values stay integer
cents. `net_total_cents` sums the discounted `total_cents` of a customer's
exported orders.

The smoke tests run with:

    python -m unittest discover -s tests
