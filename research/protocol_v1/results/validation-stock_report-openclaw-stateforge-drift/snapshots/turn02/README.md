# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three files into `--output-dir` (created if missing):

- `inventory.json` — one row per SKU/warehouse with quantities, movement count, and stock value.
- `low_stock.json` — the same rows whose `quantity_units` is below the product's `reorder_point_units`.
- `warehouse_totals.json` — keyed by `warehouse_id`, with `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

Both derived reports are built from the aggregated inventory rows, so they share the same movement deduplication.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
