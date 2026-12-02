"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products):
    """Return inventory rows whose quantity is below the product reorder point."""
    reorder_by_sku = {
        product["sku"]: int(product.get("reorder_point_units", 0)) for product in products
    }
    return [row for row in rows if row["quantity_units"] < reorder_by_sku[row["sku"]]]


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
