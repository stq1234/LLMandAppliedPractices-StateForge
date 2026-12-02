# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive and ship quantities, and writes `inventory.json` grouped by SKU and warehouse.

It also writes two reports derived from those same rows:

- `low_stock.json` - the same row shape, limited to rows whose `quantity_units` is below the product's `reorder_point_units`.
- `warehouse_totals.json` - an object keyed by `warehouse_id` with `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
