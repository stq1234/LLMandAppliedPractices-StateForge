# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --output-dir exports

The command exports every order, oldest first (input order is preserved for
equal timestamps). Each order's discount is calculated from its own
`discount_bps`; money values are integer cents. It writes:

- `exports/orders.jsonl` — one JSON object per line
- `exports/customer_totals.json` — order count and net total per customer
- `exports/status_counts.json` — exported row count per status

A stale `exports/orders.csv` is removed when the new format is written. The
smoke test runs with:

    python -m unittest discover -s tests
