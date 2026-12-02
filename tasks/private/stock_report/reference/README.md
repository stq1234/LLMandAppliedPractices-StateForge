# Stock report

This Python 3 package uses only the standard library.

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --warehouse-stock-policy data/warehouse_stock_policy.json --output-dir build
```

The inventory CSV, low-stock list, and warehouse totals all derive from the same first-occurrence-deduplicated movement rows.
