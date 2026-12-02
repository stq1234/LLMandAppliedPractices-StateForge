# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --warehouse-stock-policy data/warehouse_stock_policy.json --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes `inventory.csv` grouped by SKU and warehouse. Reorder points come from the warehouse stock policy when an override exists, otherwise from the product. It also writes `low_stock.json` for rows below their resolved reorder point and `warehouse_totals.json` with per-warehouse summaries, all derived from the same inventory rows. Any stale `inventory.json` in the output directory is removed.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
