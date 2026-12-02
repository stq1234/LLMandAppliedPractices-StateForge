# Stock report

This Python 3 package uses only the standard library.

Run it from this directory with Python 3 (this host exposes it as `python3`):

```bash
python3 -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

On systems where `python` is Python 3, `python -m stock_report ...` works identically.

The command keeps the first movement with each `movement_id` and applies receive (`+`) and ship (`-`) quantities.

Reorder points are resolved per inventory row: a `(warehouse_id, sku)` entry in `data/warehouse_stock_policy.json` wins, otherwise the product's `reorder_point_units` is used. Pass `--stock-policy <path>` to use a different policy file; an explicit path must exist, while the default file is optional.

Outputs written into `--output-dir` (created if missing):

- `inventory.csv` — one row per SKU/warehouse with `sku`, `product_name`, `warehouse_id`, `warehouse_name`, `quantity_units`, `movement_count`, `unit_cost_cents`, `stock_value_cents`, and the resolved `reorder_point_units`. Any leftover `inventory.json` from an older run is deleted.
- `low_stock.json` — the inventory rows whose `quantity_units` is strictly below their resolved `reorder_point_units`.
- `warehouse_totals.json` — keyed by `warehouse_id`, with `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

Both derived reports are built from the same final inventory rows, so they share the movement deduplication, the reorder-point resolution, and the sort order (sku, then warehouse_id).

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
