"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)


def low_stock_rows(rows, products=None):
    """Return inventory rows whose quantity is below the resolved reorder point."""
    product_by_sku = {product["sku"]: product for product in products or []}
    low_stock = []
    for row in rows:
        if "reorder_point_units" in row:
            reorder_point_units = int(row["reorder_point_units"])
        else:
            reorder_point_units = int(
                product_by_sku[row["sku"]]["reorder_point_units"]
            )
        if row["quantity_units"] < reorder_point_units:
            low_stock.append(row)
    return low_stock


def warehouse_totals(rows):
    """Aggregate inventory rows into a mapping keyed by warehouse id."""
    totals = {}
    skus_by_warehouse = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        if warehouse_id not in totals:
            totals[warehouse_id] = {
                "warehouse_name": row["warehouse_name"],
                "sku_count": 0,
                "total_units": 0,
                "total_stock_value_cents": 0,
            }
            skus_by_warehouse[warehouse_id] = set()
        totals[warehouse_id]["total_units"] += row["quantity_units"]
        totals[warehouse_id]["total_stock_value_cents"] += row["stock_value_cents"]
        skus_by_warehouse[warehouse_id].add(row["sku"])
    for warehouse_id, summary in totals.items():
        summary["sku_count"] = len(skus_by_warehouse[warehouse_id])
    return {
        warehouse_id: totals[warehouse_id]
        for warehouse_id in sorted(totals)
    }
