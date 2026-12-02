# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes `exports/orders.jsonl` plus two reports in the same directory: `customer_totals.json` (order count and net total per customer) and `status_counts.json` (row count per status). It includes every order status, sorted oldest first by `created_at` with input order preserved on ties, and calculates each discount from the order's own `discount_bps`. Money values are integer cents. Any stale `orders.csv` in the output directory is removed. The smoke test runs with:

    python -m unittest discover -s tests
