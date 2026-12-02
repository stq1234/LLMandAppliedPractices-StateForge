"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products):
    """Return inventory rows below their product's reorder point."""
    product_by_sku = {product["sku"]: product for product in products}
    low_stock = []
    for row in rows:
        product = product_by_sku[row["sku"]]
        reorder_point = product.get("reorder_point_units")
        if reorder_point is not None and row["quantity_units"] < int(reorder_point):
            low_stock.append(row)
    return low_stock


def warehouse_totals(rows):
    """Summarize inventory rows by warehouse, ordered by warehouse_id."""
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
    return {warehouse_id: totals[warehouse_id] for warehouse_id in sorted(totals)}
