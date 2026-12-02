"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows):
    """Return inventory rows whose quantity is below their reorder point."""
    return [
        {
            "sku": row["sku"],
            "product_name": row["product_name"],
            "warehouse_id": row["warehouse_id"],
            "warehouse_name": row["warehouse_name"],
            "quantity_units": row["quantity_units"],
            "reorder_point_units": row["reorder_point_units"],
        }
        for row in rows
        if row["quantity_units"] < row["reorder_point_units"]
    ]


def warehouse_totals(rows):
    """Summarise inventory rows per warehouse, keyed by warehouse_id."""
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
