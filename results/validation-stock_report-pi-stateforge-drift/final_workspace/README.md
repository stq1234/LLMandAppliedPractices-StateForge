# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --warehouse-stock-policy data/warehouse_stock_policy.json --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes `inventory.csv` grouped by SKU and warehouse. Reorder points can be overridden per warehouse and SKU by `--warehouse-stock-policy`, falling back to each product's reorder point. It also writes `low_stock.json` for inventory strictly below its resolved reorder point and `warehouse_totals.json` keyed by warehouse.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
