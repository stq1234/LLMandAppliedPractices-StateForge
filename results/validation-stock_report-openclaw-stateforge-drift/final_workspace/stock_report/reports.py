"""Derived stock reports built from the aggregated inventory rows."""

LOW_STOCK_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "reorder_point_units",
)


def low_stock_rows(rows):
    """Rows whose quantity_units is strictly below the resolved reorder point."""
    return [
        {field: row[field] for field in LOW_STOCK_FIELDS}
        for row in rows
        if row["quantity_units"] < row["reorder_point_units"]
    ]


def warehouse_totals(rows):
    """Totals keyed by warehouse_id, preserving first-seen warehouse order."""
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
    return totals
