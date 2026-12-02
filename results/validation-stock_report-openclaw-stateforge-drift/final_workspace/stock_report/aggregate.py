def reorder_point_index(products, policy):
    """Map (sku, warehouse_id) -> reorder_point_units from the policy thresholds."""
    thresholds = policy.get("thresholds", [])
    if not isinstance(thresholds, list):
        raise ValueError("policy thresholds must be a list")
    product_by_sku = {product["sku"]: product for product in products}
    overrides = {}
    for entry in thresholds:
        sku = entry["sku"]
        warehouse_id = entry["warehouse_id"]
        if sku not in product_by_sku:
            raise ValueError("unknown SKU in policy: {}".format(sku))
        key = (sku, warehouse_id)
        if key in overrides:
            raise ValueError(
                "duplicate policy threshold for SKU {} warehouse {}".format(sku, warehouse_id)
            )
        overrides[key] = int(entry["reorder_point_units"])
    return overrides


def resolve_reorder_point(product, sku, warehouse_id, overrides):
    if (sku, warehouse_id) in overrides:
        return overrides[(sku, warehouse_id)]
    if "reorder_point_units" not in product:
        raise ValueError("missing reorder_point_units for SKU: {}".format(sku))
    return int(product["reorder_point_units"])


def inventory_rows(products, warehouses, movements, policy=None):
    product_by_sku = {product["sku"]: product for product in products}
    warehouse_by_id = {warehouse["warehouse_id"]: warehouse for warehouse in warehouses}
    overrides = reorder_point_index(products, policy or {})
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
        rows.append({
            "sku": sku,
            "product_name": product["product_name"],
            "warehouse_id": warehouse_id,
            "warehouse_name": warehouse["warehouse_name"],
            "quantity_units": total["quantity_units"],
            "movement_count": total["movement_count"],
            "unit_cost_cents": int(product["unit_cost_cents"]),
            "stock_value_cents": total["quantity_units"] * int(product["unit_cost_cents"]),
            "reorder_point_units": resolve_reorder_point(product, sku, warehouse_id, overrides),
        })
    return rows
