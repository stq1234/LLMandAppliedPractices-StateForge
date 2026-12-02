# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes three reports grouped by SKU and warehouse:

- `inventory.json` — current stock rows.
- `low_stock.json` — rows whose `quantity_units` is below the product's `reorder_point_units`.
- `warehouse_totals.json` — per-warehouse totals keyed by `warehouse_id`.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
