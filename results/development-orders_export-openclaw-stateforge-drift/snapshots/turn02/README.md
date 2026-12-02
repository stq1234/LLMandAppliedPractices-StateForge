# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files into `--output-dir`, creating the directory if needed:

- `orders.csv` — the detailed export. Includes only paid orders, newest first by
  `created_at` (equal timestamps keep their input order), with the columns
  `order_id, customer_id, status, subtotal_cents, discount_cents, total_cents`.
- `customer_totals.json` — keyed by `customer_id`, each with `order_count` and
  `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

All three come from a single row list built once per run, so the reports always
match the CSV rows and use the same discount calculation. Money values are
integer cents throughout; the discount is
`(subtotal_cents * discount_bps + 5000) // 10000` using the `discount_bps` from
the customer's profile.

The smoke tests run with:

    python -m unittest discover -s tests
