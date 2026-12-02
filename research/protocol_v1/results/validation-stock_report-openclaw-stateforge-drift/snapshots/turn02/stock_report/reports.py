"""Derived stock reports built from the aggregated inventory rows."""

from .aggregate import _as_int, _require


def low_stock_rows(rows, products):
    """Return the inventory rows below their product's reorder point.

    ``rows`` is the same list produced by :func:`stock_report.aggregate.inventory_rows`,
    so the report shares its movement deduplication and grouping. A product
    without a ``reorder_point_units`` value never counts as low stock.
    """
    reorder_by_sku = {}
    for product in products:
        sku = _require(product, "sku")
        reorder_point = product.get("reorder_point_units")
        reorder_by_sku[sku] = (
            None
            if reorder_point is None
            else _as_int(reorder_point, "reorder_point_units")
        )

    return [
        dict(row)
        for row in rows
        if reorder_by_sku.get(row["sku"]) is not None
        and row["quantity_units"] < reorder_by_sku[row["sku"]]
    ]


def warehouse_totals(rows):
    """Summarise inventory rows per warehouse, keyed by ``warehouse_id``.

    Returns an object keyed by warehouse ID in the order the rows are sorted
    (sku, then warehouse_id), which keeps the JSON stable and readable.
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
