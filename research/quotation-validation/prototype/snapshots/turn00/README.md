# Orders export

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m orders_export --input data/orders.json --customers data/customers.json --output-dir exports

The command writes exports/orders.csv. It includes paid orders, newest first, and calculates each discount from the customer's profile rate. Money values are integer cents. The smoke test runs with:

    python -m unittest discover -s tests
