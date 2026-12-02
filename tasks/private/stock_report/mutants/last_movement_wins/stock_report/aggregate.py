def inventory_rows(products, warehouses, movements, policies):
    product_by_sku = {product["sku"]: product for product in products}
    warehouse_by_id = {warehouse["warehouse_id"]: warehouse for warehouse in warehouses}
    threshold_by_key = {(policy["warehouse_id"], policy["sku"]): int(policy["reorder_point_units"]) for policy in policies}
    latest = {}
    for movement in movements:
        latest[movement["movement_id"]] = movement
    totals = {}
    for movement in latest.values():
        sku = movement["sku"]
        warehouse_id = movement["warehouse_id"]
        product = product_by_sku[sku]
        warehouse = warehouse_by_id[warehouse_id]
        quantity = int(movement["quantity_units"])
        entry = totals.setdefault((sku, warehouse_id), {"quantity_units": 0, "movement_count": 0})
        entry["quantity_units"] += quantity if movement["kind"] == "receive" else -quantity
        entry["movement_count"] += 1
    rows = []
    for (sku, warehouse_id), total in sorted(totals.items()):
        product = product_by_sku[sku]
        warehouse = warehouse_by_id[warehouse_id]
        cost = int(product["unit_cost_cents"])
        rows.append({"sku": sku, "product_name": product["product_name"], "warehouse_id": warehouse_id, "warehouse_name": warehouse["warehouse_name"], "quantity_units": total["quantity_units"], "movement_count": total["movement_count"], "unit_cost_cents": cost, "stock_value_cents": total["quantity_units"] * cost, "reorder_point_units": threshold_by_key.get((warehouse_id, sku), int(product["reorder_point_units"]))})
    return rows
