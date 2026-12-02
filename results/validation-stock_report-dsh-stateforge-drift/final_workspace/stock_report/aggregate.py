def _reorder_point_overrides(thresholds):
    if thresholds is None:
        return {}
    if isinstance(thresholds, dict):
        thresholds = thresholds.get("thresholds", [])
    return {
        (threshold["warehouse_id"], threshold["sku"]): int(threshold["reorder_point_units"])
        for threshold in thresholds
    }


def inventory_rows(products, warehouses, movements, thresholds=None, policy=None):
    if thresholds is None:
        thresholds = policy
    product_by_sku = {product["sku"]: product for product in products}
    warehouse_by_id = {warehouse["warehouse_id"]: warehouse for warehouse in warehouses}
    reorder_overrides = _reorder_point_overrides(thresholds)
    totals = {}
    seen = set()
    for movement in movements:
        movement_id = movement["movement_id"]
        if movement_id in seen:
            continue
        seen.add(movement_id)
        sku = movement["sku"]
        warehouse_id = movement["warehouse_id"]
        if sku not in product_by_sku:
            raise ValueError("unknown SKU: {}".format(sku))
        if warehouse_id not in warehouse_by_id:
            raise ValueError("unknown warehouse: {}".format(warehouse_id))
        quantity = int(movement["quantity_units"])
        if quantity <= 0:
            raise ValueError("quantity_units must be positive")
        if movement["kind"] not in ("receive", "ship"):
            raise ValueError("unknown movement kind: {}".format(movement["kind"]))
        key = (sku, warehouse_id)
        entry = totals.setdefault(key, {"quantity_units": 0, "movement_count": 0})
        entry["quantity_units"] += quantity if movement["kind"] == "receive" else -quantity
        entry["movement_count"] += 1
    rows = []
    for (sku, warehouse_id), total in sorted(totals.items()):
        product = product_by_sku[sku]
        warehouse = warehouse_by_id[warehouse_id]
        unit_cost_cents = int(product["unit_cost_cents"])
        reorder_point_units = reorder_overrides.get((warehouse_id, sku))
        if reorder_point_units is None:
            reorder_point_units = int(product["reorder_point_units"])
        rows.append({
            "sku": sku,
            "product_name": product["product_name"],
            "warehouse_id": warehouse_id,
            "warehouse_name": warehouse["warehouse_name"],
            "quantity_units": total["quantity_units"],
            "movement_count": total["movement_count"],
            "unit_cost_cents": unit_cost_cents,
            "stock_value_cents": total["quantity_units"] * unit_cost_cents,
            "reorder_point_units": reorder_point_units,
        })
    return rows
