"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products=None):
    """Return low-stock rows with their resolved reorder points."""
    product_reorder_points = {}
    if products is not None:
        product_reorder_points = {
            product["sku"]: int(product["reorder_point_units"])
            for product in products
        }
    selected = []
    for row in rows:
        if "reorder_point_units" in row:
            reorder_point_units = int(row["reorder_point_units"])
        elif products is not None:
            reorder_point_units = product_reorder_points[row["sku"]]
        else:
            raise KeyError("reorder_point_units")
        if row["quantity_units"] < reorder_point_units:
            selected.append({
                "sku": row["sku"],
                "product_name": row["product_name"],
                "warehouse_id": row["warehouse_id"],
                "warehouse_name": row["warehouse_name"],
                "quantity_units": row["quantity_units"],
                "reorder_point_units": reorder_point_units,
            })
    return selected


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
