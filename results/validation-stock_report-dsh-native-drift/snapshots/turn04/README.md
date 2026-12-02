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

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and resolves reorder points from the policy's `(warehouse_id, sku)` thresholds, falling back to the product's `reorder_point_units`.

It writes three reports to the output directory:

- `inventory.csv`: stock grouped by SKU and warehouse, including warehouse name and resolved `reorder_point_units`.
- `low_stock.json`: inventory rows where `quantity_units` is strictly below the resolved reorder point, with only SKU, product, warehouse, quantity, and reorder-point details.
- `warehouse_totals.json`: per-warehouse `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

All three reports are built from the same aggregated inventory rows. Any stale `inventory.json` in the output directory is removed.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
