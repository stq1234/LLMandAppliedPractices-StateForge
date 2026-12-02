# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three reports grouped by SKU and warehouse:

- `inventory.csv` — current stock rows, including `warehouse_name` and the resolved `reorder_point_units`.
- `low_stock.json` — rows whose `quantity_units` is strictly below their resolved `reorder_point_units`.
- `warehouse_totals.json` — per-warehouse totals keyed by `warehouse_id`.

Reorder-point overrides are read from `data/warehouse_stock_policy.json` (or a `warehouse_stock_policy.json` beside the input files). Use `--stock-policy PATH` to select a specific policy file. Overrides are keyed by `(warehouse_id, sku)` and fall back to the product's `reorder_point_units`.

If `build/inventory.json` exists from an older run, it is removed when the new `inventory.csv` is written.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
