# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three reports to the output directory:

- `inventory.csv` — stock grouped by SKU and warehouse, including the resolved reorder point.
- `low_stock.json` — inventory rows whose `quantity_units` is strictly below `reorder_point_units`.
- `warehouse_totals.json` — totals keyed by warehouse ID.

Reorder points default to each product's `reorder_point_units`. A per-warehouse, per-SKU override can be supplied in `data/warehouse_stock_policy.json` (or through `--warehouse-stock-policy`):

```json
{
  "overrides": [
    {"warehouse_id": "WH-N", "sku": "SKU-A", "reorder_point_units": 4}
  ]
}
```

Any stale `inventory.json` in the output directory is removed.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
