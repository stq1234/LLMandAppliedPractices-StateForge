"""Derive summary reports from aggregated inventory rows."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products):
    """Return inventory rows below their product's reorder point."""
    reorder_point_by_sku = {
        product["sku"]: int(product["reorder_point_units"])
        for product in products
    }
    return [
        dict(row)
        for row in rows
        if row["quantity_units"] < reorder_point_by_sku[row["sku"]]
    ]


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
