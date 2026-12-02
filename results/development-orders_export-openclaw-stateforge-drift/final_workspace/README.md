# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory (use `python3`; `python` may not be on PATH):

    python3 -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes three files into `--output-dir`, creating the directory if needed:

- `orders.jsonl` — the detailed export, one JSON object per line with the fields
  `order_id, customer_id, status, subtotal_cents, discount_cents, total_cents`.
  Every order is included regardless of status, sorted oldest first by
  `created_at`; equal timestamps keep their input order.
- `customer_totals.json` — keyed by `customer_id`, each with `order_count` and
  `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

All three are written from a single row list built once per run, so the reports
always cover exactly the exported rows and use the same discount calculation.
Money values are integer cents throughout; the discount is
`(subtotal_cents * discount_bps + 5000) // 10000`, using each order's own
`discount_bps`. Any leftover `orders.csv` from an earlier CSV-based run is
removed from the output directory.

The smoke tests run with:

    python3 -m unittest discover -s tests
