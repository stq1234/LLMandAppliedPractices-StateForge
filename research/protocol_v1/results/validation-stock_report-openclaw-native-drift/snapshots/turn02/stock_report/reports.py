"""Report builders derived from aggregated inventory rows."""

from .aggregate import as_int


def product_reorder_points(products):
    """Map SKU to its reorder point, ignoring products without one."""
    points = {}
    for product in products:
        if not isinstance(product, dict) or "sku" not in product:
            continue
        if "reorder_point_units" not in product:
            continue
        points[product["sku"]] = as_int(
            product["reorder_point_units"],
            "product {!r} reorder_point_units".format(product["sku"]),
        )
    return points


def low_stock_rows(rows, products):
    """Return inventory rows whose quantity is below the product reorder point."""
    points = product_reorder_points(products)
    result = []
    for row in rows:
        point = points.get(row["sku"])
        if point is not None and row["quantity_units"] < point:
            result.append(dict(row))
    return result


def warehouse_totals(rows):
    """Summarise inventory rows by warehouse, keyed by warehouse_id."""
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.setdefault(
            warehouse_id,
            {
                "warehouse_name": row["warehouse_name"],
                "sku_count": 0,
                "total_units": 0,
                "total_stock_value_cents": 0,
            },
        )
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return {warehouse_id: totals[warehouse_id] for warehouse_id in sorted(totals)}
