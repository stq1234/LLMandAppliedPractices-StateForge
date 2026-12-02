"""Stock report summary helpers."""


LOW_STOCK_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "reorder_point_units",
)

INVENTORY_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "movement_count",
    "unit_cost_cents",
    "stock_value_cents",
    "reorder_point_units",
)


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows):
    """Return inventory rows strictly below their resolved reorder point."""
    return [
        {field: row[field] for field in LOW_STOCK_FIELDS}
        for row in rows
        if row["quantity_units"] < row["reorder_point_units"]
    ]


def warehouse_totals(rows):
    """Summarize inventory rows per warehouse, keyed by warehouse_id."""
    totals = {}
    for row in rows:
        entry = totals.get(row["warehouse_id"])
        if entry is None:
            entry = totals[row["warehouse_id"]] = {
                "warehouse_name": row["warehouse_name"],
                "sku_count": 0,
                "total_units": 0,
                "total_stock_value_cents": 0,
            }
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return {warehouse_id: totals[warehouse_id] for warehouse_id in sorted(totals)}
