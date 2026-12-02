"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products):
    """Return inventory rows below their product's reorder point."""
    reorder_points = {
        product["sku"]: int(product["reorder_point_units"])
        for product in products
    }
    return [
        row for row in rows
        if row["quantity_units"] < reorder_points[row["sku"]]
    ]


def warehouse_totals(rows):
    """Return per-warehouse totals keyed by warehouse_id."""
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        total = totals.setdefault(warehouse_id, {
            "warehouse_name": row["warehouse_name"],
            "sku_count": 0,
            "total_units": 0,
            "total_stock_value_cents": 0,
        })
        total["sku_count"] += 1
        total["total_units"] += row["quantity_units"]
        total["total_stock_value_cents"] += row["stock_value_cents"]
    return {
        warehouse_id: totals[warehouse_id]
        for warehouse_id in sorted(totals)
    }
