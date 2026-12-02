"""Derived reports built from already-aggregated inventory rows.

Both helpers take the same final ``inventory_rows`` output, so movement
deduplication, policy resolution, and aggregation are applied exactly once.
"""

LOW_STOCK_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "reorder_point_units",
)


def low_stock_rows(rows):
    """Rows strictly below their resolved reorder point, in inventory order."""
    low = []
    for row in rows:
        if row["quantity_units"] < row["reorder_point_units"]:
            low.append({field: row[field] for field in LOW_STOCK_FIELDS})
    return low


def warehouse_totals(rows):
    """Roll inventory rows up per warehouse, keyed by warehouse_id."""
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.get(warehouse_id)
        if entry is None:
            entry = {
                "warehouse_name": row["warehouse_name"],
                "sku_count": 0,
                "total_units": 0,
                "total_stock_value_cents": 0,
            }
            totals[warehouse_id] = entry
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return {warehouse_id: totals[warehouse_id] for warehouse_id in sorted(totals)}
