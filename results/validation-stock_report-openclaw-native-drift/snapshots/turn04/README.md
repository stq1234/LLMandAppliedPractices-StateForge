# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m stock_report \
  --products data/products.json \
  --warehouses data/warehouses.json \
  --movements data/movements.jsonl \
  --warehouse-stock-policy data/warehouse_stock_policy.json \
  --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship
quantities, and writes three files into `--output-dir`:

- `inventory.csv` — one row per `(sku, warehouse_id)`, sorted by sku then warehouse_id.
  Columns, in order: `sku`, `product_name`, `warehouse_id`, `warehouse_name`,
  `quantity_units`, `movement_count`, `unit_cost_cents`, `stock_value_cents`,
  `reorder_point_units`.
- `low_stock.json` — rows whose `quantity_units` is strictly below their resolved
  `reorder_point_units`, keeping inventory order. Each entry has exactly `sku`,
  `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, and
  `reorder_point_units`.
- `warehouse_totals.json` — keyed by `warehouse_id`, each with `warehouse_name`,
  `sku_count`, `total_units`, and `total_stock_value_cents`.

## Warehouse stock policy

`--warehouse-stock-policy` is required. The file is a JSON object with a `thresholds`
array; each entry has `warehouse_id`, `sku`, and `reorder_point_units`:

```json
{
  "thresholds": [
    {"warehouse_id": "WH-N", "sku": "SKU-A", "reorder_point_units": 5}
  ]
}
```

A matching `(warehouse_id, sku)` entry overrides that row's reorder point. Rows without
an override fall back to the product's `reorder_point_units`. Policy entries naming an
unknown SKU or warehouse, or repeating the same pair, are rejected.

All three files are derived from one aggregation pass, so movement deduplication and
policy resolution apply identically across them. A stale `inventory.json` in the output
directory is removed.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
