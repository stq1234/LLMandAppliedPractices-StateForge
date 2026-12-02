# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three files into `--output-dir`:

- `inventory.json` — grouped by SKU and warehouse, sorted by sku then warehouse_id.
- `low_stock.json` — the same row shape, limited to rows whose `quantity_units` is strictly below that product's `reorder_point_units`.
- `warehouse_totals.json` — keyed by `warehouse_id`, each with `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

All three are derived from one aggregation pass, so movement deduplication applies identically across them.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
