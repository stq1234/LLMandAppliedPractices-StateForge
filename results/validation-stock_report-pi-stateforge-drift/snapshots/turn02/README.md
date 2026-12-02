# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes `inventory.json` grouped by SKU and warehouse. It also writes `low_stock.json` for inventory below each product's reorder point and `warehouse_totals.json` keyed by warehouse.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
