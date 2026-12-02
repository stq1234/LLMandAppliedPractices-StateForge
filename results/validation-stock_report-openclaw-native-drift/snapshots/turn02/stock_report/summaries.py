"""Derived reports built from already-aggregated inventory rows.

Both helpers take the same ``inventory_rows`` output so that movement
deduplication and per-(sku, warehouse) aggregation are applied exactly once.
"""


def reorder_points(products):
    """Map sku -> reorder_point_units, rejecting missing or malformed values."""
    points = {}
    for product in products:
        sku = product["sku"]
        if "reorder_point_units" not in product:
            raise ValueError("missing reorder_point_units for SKU: {}".format(sku))
        try:
            points[sku] = int(product["reorder_point_units"])
        except (TypeError, ValueError) as error:
            raise ValueError(
                "invalid reorder_point_units for SKU {}: {}".format(sku, product["reorder_point_units"])
            ) from error
    return points


def low_stock_rows(rows, products):
    """Inventory rows whose quantity_units is strictly below the reorder point."""
    points = reorder_points(products)
    low = []
    for row in rows:
        sku = row["sku"]
        if sku not in points:
            raise ValueError("unknown SKU: {}".format(sku))
        if row["quantity_units"] < points[sku]:
            low.append(dict(row))
    return low


def warehouse_totals(rows):
    """Roll inventory rows up per warehouse, keyed by warehouse_id."""
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.get(warehouse_id)
        if entry is None:
            entry = {
                "warehouse_name": row["warehouse_name"],
                "sku_count": 0,
                "total_units": 0,
                "total_stock_value_cents": 0,
            }
            totals[warehouse_id] = entry
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return {warehouse_id: totals[warehouse_id] for warehouse_id in sorted(totals)}
