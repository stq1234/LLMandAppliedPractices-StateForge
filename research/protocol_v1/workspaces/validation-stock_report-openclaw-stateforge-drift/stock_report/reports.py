"""Derived stock reports built from the aggregated inventory rows."""


def low_stock_rows(rows):
    """Return the inventory rows strictly below their resolved reorder point.

    ``rows`` is the exact list produced by
    :func:`stock_report.aggregate.inventory_rows`, so the report shares its
    movement deduplication, grouping, and (warehouse, sku) reorder-point
    overrides. Rows with no resolvable reorder point are never low stock.
    """
    return [
        dict(row)
        for row in rows
        if row.get("reorder_point_units") is not None
        and row["quantity_units"] < row["reorder_point_units"]
    ]


def warehouse_totals(rows):
    """Summarise inventory rows per warehouse, keyed by ``warehouse_id``.

    Keys are emitted in sorted order so the JSON file stays stable.
    """
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.get(warehouse_id)
        if entry is None:
            entry = totals[warehouse_id] = {
                "warehouse_name": row["warehouse_name"],
                "sku_count": 0,
                "total_units": 0,
                "total_stock_value_cents": 0,
            }
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return {warehouse_id: totals[warehouse_id] for warehouse_id in sorted(totals)}


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)
