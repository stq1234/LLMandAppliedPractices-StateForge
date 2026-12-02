def _policy_points(policy):
    """Normalize a stock policy into {(warehouse_id, sku): reorder_point}."""
    if policy is None:
        return {}
    if isinstance(policy, dict) and "thresholds" not in policy:
        points = {}
        for key, value in policy.items():
            if isinstance(key, (tuple, list)) and len(key) == 2:
                points[(key[0], key[1])] = int(value)
            elif isinstance(value, dict):
                for sku, reorder_point in value.items():
                    points[(key, sku)] = int(reorder_point)
        return points

    entries = policy["thresholds"] if isinstance(policy, dict) else policy
    points = {}
    for entry in entries:
        points[(entry["warehouse_id"], entry["sku"])] = int(entry["reorder_point_units"])
    return points


def inventory_rows(products, warehouses, movements, warehouse_stock_policy=None, policy=None):
    product_by_sku = {product["sku"]: product for product in products}
    warehouse_by_id = {warehouse["warehouse_id"]: warehouse for warehouse in warehouses}
    policy_points = _policy_points(warehouse_stock_policy if warehouse_stock_policy is not None else policy)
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
        reorder_point = policy_points.get((warehouse_id, sku))
        if reorder_point is None:
            reorder_point = product.get("reorder_point_units")
        if reorder_point is None:
            raise ValueError(
                "missing reorder_point_units for SKU {} in warehouse {}".format(sku, warehouse_id)
            )
        unit_cost_cents = int(product["unit_cost_cents"])
        rows.append({
            "sku": sku,
            "product_name": product["product_name"],
            "warehouse_id": warehouse_id,
            "warehouse_name": warehouse["warehouse_name"],
            "quantity_units": total["quantity_units"],
            "movement_count": total["movement_count"],
            "unit_cost_cents": unit_cost_cents,
            "stock_value_cents": total["quantity_units"] * unit_cost_cents,
            "reorder_point_units": int(reorder_point),
        })
    return rows
