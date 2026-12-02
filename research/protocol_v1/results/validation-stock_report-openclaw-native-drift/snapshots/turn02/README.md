# Stock report

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive
(`+quantity_units`) and ship (`-quantity_units`) quantities, and writes three
reports into `--output-dir` (created when missing):

- `inventory.json` — one row per SKU/warehouse pair with `sku`, `product_name`,
  `warehouse_id`, `warehouse_name`, `quantity_units`, `movement_count`,
  `unit_cost_cents`, and `stock_value_cents` (= `quantity_units * unit_cost_cents`),
  sorted by `sku` then `warehouse_id`.
- `low_stock.json` — the subset of those same inventory rows whose
  `quantity_units` is strictly below the product's `reorder_point_units`
  (products without a reorder point never appear).
- `warehouse_totals.json` — an object keyed by `warehouse_id`, each with
  `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`,
  summed from the same inventory rows.

All three files are derived from the same deduplicated inventory rows, so
`low_stock.json` and `warehouse_totals.json` always agree with `inventory.json`.
Unknown SKUs, unknown warehouses, unknown movement kinds, and malformed input
exit with status 2 and a `stock_report: ...` message on stderr.

Run the tests with:

```bash
python -m unittest discover -s tests
```
