"""Stock report summary helpers."""

LOW_STOCK_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "reorder_point_units",
)


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows):
    """Return low-stock summaries in inventory order using resolved reorder points."""
    return [
        {field: row[field] for field in LOW_STOCK_FIELDS}
        for row in rows
        if row["quantity_units"] < row["reorder_point_units"]
    ]


def warehouse_totals(rows):
    """Return totals for each warehouse represented in the inventory rows."""
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.setdefault(warehouse_id, {
            "warehouse_name": row["warehouse_name"],
            "sku_count": 0,
            "total_units": 0,
            "total_stock_value_cents": 0,
        })
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return {warehouse_id: totals[warehouse_id] for warehouse_id in sorted(totals)}
