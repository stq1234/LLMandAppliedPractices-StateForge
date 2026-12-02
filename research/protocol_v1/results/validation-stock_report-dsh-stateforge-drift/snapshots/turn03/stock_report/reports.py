"""Derive summary reports from aggregated inventory rows."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products=None):
    """Return inventory rows strictly below their resolved reorder point."""
    product_points = None
    low_stock = []
    for row in rows:
        if "reorder_point_units" in row:
            reorder_point_units = int(row["reorder_point_units"])
        else:
            if product_points is None:
                product_points = {
                    product["sku"]: int(product["reorder_point_units"])
                    for product in products or []
                }
            reorder_point_units = product_points[row["sku"]]
        if row["quantity_units"] < reorder_point_units:
            low_stock.append(dict(row))
    return low_stock


def warehouse_totals(rows):
    """Return per-warehouse totals keyed by warehouse_id."""
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.setdefault(warehouse_id, {
            "warehouse_name": row["warehouse_name"],
            "skus": set(),
            "total_units": 0,
            "total_stock_value_cents": 0,
        })
        entry["skus"].add(row["sku"])
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]

    return {
        warehouse_id: {
            "warehouse_name": totals[warehouse_id]["warehouse_name"],
            "sku_count": len(totals[warehouse_id]["skus"]),
            "total_units": totals[warehouse_id]["total_units"],
            "total_stock_value_cents": totals[warehouse_id]["total_stock_value_cents"],
        }
        for warehouse_id in sorted(totals)
    }
