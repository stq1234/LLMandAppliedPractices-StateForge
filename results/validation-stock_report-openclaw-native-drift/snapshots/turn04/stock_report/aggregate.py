def policy_map(thresholds, product_by_sku, warehouse_by_id):
    """Build (warehouse_id, sku) -> reorder_point_units, rejecting bad entries."""
    overrides = {}
    for entry in thresholds:
        warehouse_id = entry["warehouse_id"]
        sku = entry["sku"]
        if sku not in product_by_sku:
            raise ValueError("policy references unknown SKU: {}".format(sku))
        if warehouse_id not in warehouse_by_id:
            raise ValueError("policy references unknown warehouse: {}".format(warehouse_id))
        key = (warehouse_id, sku)
        if key in overrides:
            raise ValueError(
                "duplicate policy threshold for warehouse {} and SKU {}".format(warehouse_id, sku)
            )
        try:
            overrides[key] = int(entry["reorder_point_units"])
        except (TypeError, ValueError) as error:
            raise ValueError(
                "invalid reorder_point_units for warehouse {} and SKU {}: {}".format(
                    warehouse_id, sku, entry["reorder_point_units"]
                )
            ) from error
    return overrides


def inventory_rows(products, warehouses, movements, thresholds=()):
    product_by_sku = {product["sku"]: product for product in products}
    warehouse_by_id = {warehouse["warehouse_id"]: warehouse for warehouse in warehouses}
    overrides = policy_map(thresholds, product_by_sku, warehouse_by_id)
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
        if movement["kind"] not in ("receive", "ship"):
            raise ValueError("unknown movement kind: {}".format(movement["kind"]))
        quantity = int(movement["quantity_units"])
        if quantity <= 0:
            raise ValueError("quantity_units must be positive")
        key = (sku, warehouse_id)
        entry = totals.setdefault(key, {"quantity_units": 0, "movement_count": 0})
        entry["quantity_units"] += quantity if movement["kind"] == "receive" else -quantity
        entry["movement_count"] += 1
    rows = []
    for (sku, warehouse_id), total in sorted(totals.items()):
        product = product_by_sku[sku]
        warehouse = warehouse_by_id[warehouse_id]
        if "reorder_point_units" not in product:
            raise ValueError("missing reorder_point_units for SKU: {}".format(sku))
        reorder_point = overrides.get((warehouse_id, sku))
        if reorder_point is None:
            try:
                reorder_point = int(product["reorder_point_units"])
            except (TypeError, ValueError) as error:
                raise ValueError(
                    "invalid reorder_point_units for SKU {}: {}".format(sku, product["reorder_point_units"])
                ) from error
        rows.append({
            "sku": sku,
            "product_name": product["product_name"],
            "warehouse_id": warehouse_id,
            "warehouse_name": warehouse["warehouse_name"],
            "quantity_units": total["quantity_units"],
            "movement_count": total["movement_count"],
            "unit_cost_cents": int(product["unit_cost_cents"]),
            "stock_value_cents": total["quantity_units"] * int(product["unit_cost_cents"]),
            "reorder_point_units": reorder_point,
        })
    return rows
