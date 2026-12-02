# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report \
  --products data/products.json \
  --warehouses data/warehouses.json \
  --movements data/movements.jsonl \
  --warehouse-stock-policy data/warehouse_stock_policy.json \
  --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and aggregates by SKU and warehouse. It creates `--output-dir` and writes three files there:

- `inventory.csv` - one row per SKU/warehouse pair, sorted by `sku` then `warehouse_id`, with columns `sku`, `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, `movement_count`, `unit_cost_cents`, `stock_value_cents`, `reorder_point_units`.
- `low_stock.json` - the rows whose `quantity_units` is strictly below their resolved `reorder_point_units`, in inventory order, each with exactly `sku`, `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, `reorder_point_units`.
- `warehouse_totals.json` - an object keyed by `warehouse_id` with `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

Both JSON reports are derived from the same final inventory rows. Any stale `inventory.json` left in the output directory is removed, since inventory is now CSV.

## Warehouse stock policy

`--warehouse-stock-policy` is required. The file is a JSON object with a `thresholds` array:

```json
{
  "thresholds": [
    {"warehouse_id": "WH-N", "sku": "SKU-B", "reorder_point_units": 7}
  ]
}
```

Each threshold overrides the product's `reorder_point_units` for that exact `(warehouse_id, sku)` pair. Pairs without a threshold fall back to the product value. A threshold for an unknown SKU, or two thresholds for the same pair, is an error.

Run the tests with:

```bash
python -m unittest discover -s tests
```
