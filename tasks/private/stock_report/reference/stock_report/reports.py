def low_stock(rows):
    return [
        {key: row[key] for key in ("sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "reorder_point_units")}
        for row in rows
        if row["quantity_units"] < row["reorder_point_units"]
    ]


def warehouse_totals(rows):
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.setdefault(warehouse_id, {"warehouse_name": row["warehouse_name"], "sku_count": 0, "total_units": 0, "total_stock_value_cents": 0})
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return {key: totals[key] for key in sorted(totals)}
