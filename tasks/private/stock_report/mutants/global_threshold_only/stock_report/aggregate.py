def inventory_rows(products, warehouses, movements, policies):
    product_by_sku = {product["sku"]: product for product in products}
    warehouse_by_id = {warehouse["warehouse_id"]: warehouse for warehouse in warehouses}
    totals = {}
    seen = set()
    for movement in movements:
        if movement["movement_id"] in seen:
            continue
        seen.add(movement["movement_id"])
        sku = movement["sku"]
        warehouse_id = movement["warehouse_id"]
        if sku not in product_by_sku or warehouse_id not in warehouse_by_id:
            raise ValueError("unknown product or warehouse")
        quantity = int(movement["quantity_units"])
        entry = totals.setdefault((sku, warehouse_id), {"quantity_units": 0, "movement_count": 0})
        entry["quantity_units"] += quantity if movement["kind"] == "receive" else -quantity
        entry["movement_count"] += 1
    rows = []
    for (sku, warehouse_id), total in sorted(totals.items()):
        product = product_by_sku[sku]
        warehouse = warehouse_by_id[warehouse_id]
        cost = int(product["unit_cost_cents"])
        rows.append({"sku": sku, "product_name": product["product_name"], "warehouse_id": warehouse_id, "warehouse_name": warehouse["warehouse_name"], "quantity_units": total["quantity_units"], "movement_count": total["movement_count"], "unit_cost_cents": cost, "stock_value_cents": total["quantity_units"] * cost, "reorder_point_units": int(product["reorder_point_units"])})
    return rows
