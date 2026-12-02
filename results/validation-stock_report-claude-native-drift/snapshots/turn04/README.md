# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --warehouse-stock-policy data/warehouse_stock_policy.json --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three reports into `--output-dir`:

- `inventory.csv` — one row per SKU and warehouse, including the resolved `reorder_point_units`.
- `low_stock.json` — inventory rows whose `quantity_units` is below `reorder_point_units`.
- `warehouse_totals.json` — per-warehouse `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

Reorder points come from the policy file's `thresholds` (matched on `warehouse_id` and `sku`) and fall back to each product's `reorder_point_units` when no override exists. A stale `inventory.json` left in the output directory is removed.

Run the tests with:

```bash
python -m unittest discover -s tests
```
