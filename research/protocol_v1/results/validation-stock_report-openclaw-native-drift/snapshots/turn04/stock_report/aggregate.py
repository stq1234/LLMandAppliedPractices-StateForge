"""Aggregate stock movements into inventory rows."""

RECEIVE = "receive"
SHIP = "ship"
KINDS = (RECEIVE, SHIP)

REQUIRED_PRODUCT_FIELDS = ("sku", "product_name", "unit_cost_cents")
REQUIRED_WAREHOUSE_FIELDS = ("warehouse_id", "warehouse_name")
REQUIRED_MOVEMENT_FIELDS = (
    "movement_id",
    "sku",
    "warehouse_id",
    "kind",
    "quantity_units",
)


def as_int(value, label):
    """Return *value* as an int, rejecting booleans and fractions."""
    if isinstance(value, bool):
        raise ValueError("{} must be an integer".format(label))
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        raise ValueError("{} must be an integer".format(label))
    if isinstance(value, str):
        try:
            return int(value.strip(), 10)
        except ValueError:
            raise ValueError("{} must be an integer".format(label)) from None
    raise ValueError("{} must be an integer".format(label))


def _index(rows, key, label):
    index = {}
    for position, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError("{} entry {} must be an object".format(label, position))
        if key not in row:
            raise ValueError(
                "{} entry {} is missing {!r}".format(label, position, key)
            )
        index[row[key]] = row
    return index


def _sorted_keys(keys):
    try:
        return sorted(keys)
    except TypeError:
        return sorted(keys, key=lambda key: tuple(str(part) for part in key))


def resolve_reorder_point(product, warehouse_id, overrides):
    """Return the effective reorder point, preferring the policy override."""
    override = overrides.get((warehouse_id, product["sku"]))
    if override is not None:
        return override
    if "reorder_point_units" not in product:
        return None
    return as_int(
        product["reorder_point_units"],
        "product {!r} reorder_point_units".format(product["sku"]),
    )


def inventory_rows(products, warehouses, movements, overrides=None):
    """Build sorted inventory rows from products, warehouses and movements.

    *overrides* maps ``(warehouse_id, sku)`` to a reorder point that replaces
    the product level ``reorder_point_units`` for that pair. Each emitted row
    carries the resolved ``reorder_point_units`` (or ``None`` when neither an
    override nor a product value exists).
    """
    overrides = overrides or {}
    product_by_sku = _index(products, "sku", "product")
    warehouse_by_id = _index(warehouses, "warehouse_id", "warehouse")

    totals = {}
    seen = set()
    for position, movement in enumerate(movements, 1):
        if not isinstance(movement, dict):
            raise ValueError("movement {} must be a JSON object".format(position))
        for field in REQUIRED_MOVEMENT_FIELDS:
            if field not in movement:
                raise ValueError(
                    "movement {} is missing {!r}".format(position, field)
                )

        try:
            movement_id = movement["movement_id"]
            already_seen = movement_id in seen
        except TypeError:
            raise ValueError(
                "movement {} has an invalid movement_id".format(position)
            ) from None
        if already_seen:
            continue
        seen.add(movement_id)

        sku = movement["sku"]
        warehouse_id = movement["warehouse_id"]

        if sku not in product_by_sku:
            raise ValueError("unknown product: {}".format(sku))
        if warehouse_id not in warehouse_by_id:
            raise ValueError("unknown warehouse: {}".format(warehouse_id))

        kind = movement["kind"]
        if kind not in KINDS:
            raise ValueError("unknown movement kind: {}".format(kind))

        quantity = as_int(
            movement["quantity_units"],
            "movement {} quantity_units".format(position),
        )
        if quantity <= 0:
            raise ValueError(
                "movement {} quantity_units must be positive".format(position)
            )

        key = (sku, warehouse_id)
        entry = totals.setdefault(key, {"quantity_units": 0, "movement_count": 0})
        if kind == RECEIVE:
            entry["quantity_units"] += quantity
        else:
            entry["quantity_units"] -= quantity
        entry["movement_count"] += 1

    rows = []
    for sku, warehouse_id in _sorted_keys(totals):
        total = totals[(sku, warehouse_id)]
        product = product_by_sku[sku]
        warehouse = warehouse_by_id[warehouse_id]

        for field in REQUIRED_PRODUCT_FIELDS:
            if field not in product:
                raise ValueError(
                    "product {!r} is missing {!r}".format(sku, field)
                )
        for field in REQUIRED_WAREHOUSE_FIELDS:
            if field not in warehouse:
                raise ValueError(
                    "warehouse {!r} is missing {!r}".format(warehouse_id, field)
                )

        unit_cost_cents = as_int(
            product["unit_cost_cents"],
            "product {!r} unit_cost_cents".format(sku),
        )
        quantity_units = total["quantity_units"]
        rows.append(
            {
                "sku": sku,
                "product_name": product["product_name"],
                "warehouse_id": warehouse_id,
                "warehouse_name": warehouse["warehouse_name"],
                "quantity_units": quantity_units,
                "movement_count": total["movement_count"],
                "unit_cost_cents": unit_cost_cents,
                "stock_value_cents": quantity_units * unit_cost_cents,
                "reorder_point_units": resolve_reorder_point(
                    product, warehouse_id, overrides
                ),
            }
        )
    return rows


def validate_overrides(overrides, products, warehouses):
    """Reject overrides that name an unknown warehouse or SKU."""
    skus = {product.get("sku") for product in products if isinstance(product, dict)}
    warehouse_ids = {
        warehouse.get("warehouse_id")
        for warehouse in warehouses
        if isinstance(warehouse, dict)
    }
    for warehouse_id, sku in overrides:
        if warehouse_id not in warehouse_ids:
            raise ValueError(
                "stock policy references unknown warehouse: {}".format(warehouse_id)
            )
        if sku not in skus:
            raise ValueError("stock policy references unknown product: {}".format(sku))
