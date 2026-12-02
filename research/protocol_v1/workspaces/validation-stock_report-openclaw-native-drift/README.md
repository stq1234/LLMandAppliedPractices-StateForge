# Stock report

This Python 3 package uses only the standard library. The commands below use
`python3`; substitute `python` where it already points at Python 3.

Run it from this directory:

```bash
python3 -m stock_report --products data/products.json --warehouses data/warehouses.json --movements data/movements.jsonl --output-dir build
```

The command keeps the first movement with each `movement_id`, applies receive
(`+quantity_units`) and ship (`-quantity_units`) quantities, and writes three
reports into `--output-dir` (created when missing):

- `inventory.csv` — one row per SKU/warehouse pair with `sku`, `product_name`,
  `warehouse_id`, `warehouse_name`, `quantity_units`, `movement_count`,
  `unit_cost_cents`, `stock_value_cents` (= `quantity_units * unit_cost_cents`),
  and the resolved `reorder_point_units`, sorted by `sku` then `warehouse_id`.
- `low_stock.json` — the subset of those same inventory rows whose
  `quantity_units` is strictly below their resolved `reorder_point_units`
  (rows with no reorder point never appear).
- `warehouse_totals.json` — an object keyed by `warehouse_id`, each with
  `warehouse_name`, `sku_count`, `total_units`, and `total_stock_value_cents`,
  summed from the same inventory rows.

Any `inventory.json` left by an older run is deleted when the reports are
written. Unknown SKUs, unknown warehouses, unknown movement kinds, malformed
input, and policy entries naming unknown SKUs or warehouses exit with status 2
and a `stock_report: ...` message on stderr.

## Reorder point policy

`reorder_point_units` is resolved per (warehouse_id, sku): a match in the stock
policy wins, otherwise the product-level `reorder_point_units` is used (blank in
the CSV when neither exists).

The policy file is read from `warehouse_stock_policy.json` beside the products
file, or from an explicit path:

```bash
python3 -m stock_report ... --stock-policy data/warehouse_stock_policy.json
```

Accepted shapes:

```json
{"warehouse_stock_policy": [{"warehouse_id": "WH-N", "sku": "SKU-A", "reorder_point_units": 5}]}
```

```json
{"overrides": [{"warehouse_id": "WH-N", "sku": "SKU-A", "reorder_point_units": 5}]}
```

```json
{"WH-N": {"SKU-A": 5}}
```

A missing policy file simply means no overrides.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
