# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --warehouse-stock-policy data/warehouse_stock_policy.json --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three files to the output directory:

- `inventory.csv` — detail rows grouped by SKU and warehouse, with columns `sku`, `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, `movement_count`, `unit_cost_cents`, `stock_value_cents`, `reorder_point_units`. Any stale `inventory.json` in the output directory is removed.
- `low_stock.json` — inventory rows whose `quantity_units` is strictly below the resolved `reorder_point_units`, with only `sku`, `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, and `reorder_point_units`.
- `warehouse_totals.json` — keyed by `warehouse_id`, with `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

Reorder points come from `--warehouse-stock-policy`, a JSON object with a `thresholds` array of `{"warehouse_id", "sku", "reorder_point_units"}` entries. A threshold matching the row's `(warehouse_id, sku)` overrides the product's `reorder_point_units`; otherwise the product value is used.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
