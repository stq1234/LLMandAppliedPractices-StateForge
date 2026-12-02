# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --warehouse-stock-policy data/warehouse_stock_policy.json --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three reports to the output directory:

- `inventory.csv` — stock grouped by SKU and warehouse, with resolved reorder points. Columns are `sku`, `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, `movement_count`, `unit_cost_cents`, `stock_value_cents`, and `reorder_point_units`.
- `low_stock.json` — rows below their resolved reorder point, with `sku`, `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, and `reorder_point_units`.
- `warehouse_totals.json` — per-warehouse totals keyed by `warehouse_id`.

The warehouse stock policy file provides per-`(warehouse_id, sku)` reorder point overrides in a `thresholds` array. Products without an override use their own `reorder_point_units`. Any stale `inventory.json` in the output directory is removed.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
