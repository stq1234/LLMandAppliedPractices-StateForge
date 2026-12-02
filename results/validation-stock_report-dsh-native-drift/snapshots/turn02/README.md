# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three reports to the output directory:

- `inventory.json`: stock grouped by SKU and warehouse.
- `low_stock.json`: the inventory rows whose quantity is below the product's `reorder_point_units`.
- `warehouse_totals.json`: per-warehouse `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

All three reports are built from the same aggregated inventory rows.

Run the tests with:

```bash
python -m unittest discover -s tests
```
