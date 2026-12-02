"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products):
    """Return inventory rows below their product's reorder point."""
    reorder_points = {
        product["sku"]: int(product.get("reorder_point_units", 0))
        for product in products
    }
    return [
        row for row in rows
        if row["quantity_units"] < reorder_points[row["sku"]]
    ]


def warehouse_totals(rows):
    """Summarize inventory rows by warehouse, ordered by warehouse id."""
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
            "warehouse_name": entry["warehouse_name"],
            "sku_count": len(entry["skus"]),
            "total_units": entry["total_units"],
            "total_stock_value_cents": entry["total_stock_value_cents"],
        }
        for warehouse_id, entry in sorted(totals.items())
    }
