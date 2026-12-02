# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --output-dir exports

The command writes one JSON object per line to `exports/orders.jsonl`, with the fields `order_id`, `customer_id`, `status`, `subtotal_cents`, `discount_cents`, and `total_cents`. Every order status is included, ordered oldest first by `created_at`; orders sharing a timestamp keep their input order. Each discount uses that order's own `discount_bps`, rounded to the nearest cent with `(subtotal_cents * discount_bps + 5000) // 10000`. Money values are integer cents.

Any leftover `exports/orders.csv` from an earlier version of this tool is deleted.

The same `--output-dir` also receives two reports derived from the same rows and discount calculation as the JSONL:

- `customer_totals.json` — keyed by `customer_id`, with `order_count` and `net_total_cents`.
- `status_counts.json` — a count for each status present in the exported rows.

`--customers` is still accepted but ignored; it is kept only so older invocations do not fail.

The smoke test runs with:

    python -m unittest discover -s tests
