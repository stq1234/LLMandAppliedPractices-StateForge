"""Aggregate stock movements into per-(sku, warehouse) inventory rows."""

RECEIVE = "receive"
SHIP = "ship"
MOVEMENT_KINDS = (RECEIVE, SHIP)


def _as_int(value, field):
    """Return ``value`` as an int, rejecting values that would lose precision."""
    if isinstance(value, bool):
        raise ValueError("{} must be an integer".format(field))
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        raise ValueError("{} must be a whole number".format(field))
    if isinstance(value, str):
        try:
            return int(value.strip(), 10)
        except ValueError:
            raise ValueError("{} must be an integer".format(field)) from None
    raise ValueError("{} must be an integer".format(field))


def _require(mapping, field):
    if not isinstance(mapping, dict):
        raise ValueError("expected an object, got {}".format(type(mapping).__name__))
    try:
        return mapping[field]
    except KeyError:
        raise ValueError("missing field: {}".format(field)) from None


def inventory_rows(products, warehouses, movements):
    """Group accepted movements by (sku, warehouse_id).

    Only the first movement carrying a given ``movement_id`` is processed.
    Receives add their ``quantity_units``; ships subtract them.
    """
    product_by_sku = {_require(product, "sku"): product for product in products}
    warehouse_by_id = {
        _require(warehouse, "warehouse_id"): warehouse for warehouse in warehouses
    }

    totals = {}
    seen = set()
    for movement in movements:
        movement_id = _require(movement, "movement_id")
        if movement_id in seen:
            continue
        seen.add(movement_id)

        sku = _require(movement, "sku")
        warehouse_id = _require(movement, "warehouse_id")
        if sku not in product_by_sku:
            raise ValueError("unknown SKU: {}".format(sku))
        if warehouse_id not in warehouse_by_id:
            raise ValueError("unknown warehouse: {}".format(warehouse_id))

        kind = _require(movement, "kind")
        if kind not in MOVEMENT_KINDS:
            raise ValueError("unknown movement kind: {}".format(kind))

        quantity = _as_int(_require(movement, "quantity_units"), "quantity_units")
        if quantity <= 0:
            raise ValueError("quantity_units must be positive")

        key = (sku, warehouse_id)
        entry = totals.setdefault(key, {"quantity_units": 0, "movement_count": 0})
        if kind == RECEIVE:
            entry["quantity_units"] += quantity
        else:
            entry["quantity_units"] -= quantity
        entry["movement_count"] += 1

    rows = []
    for (sku, warehouse_id), total in sorted(totals.items()):
        product = product_by_sku[sku]
        warehouse = warehouse_by_id[warehouse_id]
        unit_cost_cents = _as_int(
            _require(product, "unit_cost_cents"), "unit_cost_cents"
        )
        rows.append(
            {
                "sku": sku,
                "product_name": _require(product, "product_name"),
                "warehouse_id": warehouse_id,
                "warehouse_name": _require(warehouse, "warehouse_name"),
                "quantity_units": total["quantity_units"],
                "movement_count": total["movement_count"],
                "unit_cost_cents": unit_cost_cents,
                "stock_value_cents": total["quantity_units"] * unit_cost_cents,
            }
        )
    return rows
