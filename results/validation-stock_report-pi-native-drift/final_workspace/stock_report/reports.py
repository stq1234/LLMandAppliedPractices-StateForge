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


def low_stock_rows(rows, products=None):
    """Return low-stock projections of inventory rows, preserving row order."""
    product_by_sku = None
    low_stock = []
    for row in rows:
        reorder_point = row.get("reorder_point_units")
        if reorder_point is None and products is not None:
            if product_by_sku is None:
                product_by_sku = {product["sku"]: product for product in products}
            reorder_point = product_by_sku[row["sku"]].get("reorder_point_units")
        if reorder_point is None:
            continue
        reorder_point = int(reorder_point)
        if row["quantity_units"] < reorder_point:
            entry = {field: row[field] for field in LOW_STOCK_FIELDS}
            entry["reorder_point_units"] = reorder_point
            low_stock.append(entry)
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
