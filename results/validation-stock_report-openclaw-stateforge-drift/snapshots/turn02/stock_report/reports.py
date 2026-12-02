"""Derived stock reports built from the aggregated inventory rows."""

INVENTORY_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "movement_count",
    "unit_cost_cents",
    "stock_value_cents",
)


def product_index(products):
    return {product["sku"]: product for product in products}


def low_stock_rows(rows, products):
    """Rows whose quantity_units is below their product's reorder_point_units."""
    by_sku = product_index(products)
    report = []
    for row in rows:
        product = by_sku.get(row["sku"])
        if product is None:
            raise ValueError("unknown SKU: {}".format(row["sku"]))
        if "reorder_point_units" not in product:
            raise ValueError("missing reorder_point_units for SKU: {}".format(row["sku"]))
        if row["quantity_units"] < int(product["reorder_point_units"]):
            report.append({field: row[field] for field in INVENTORY_FIELDS})
    return report


def warehouse_totals(rows):
    """Totals keyed by warehouse_id, preserving first-seen warehouse order."""
    totals = {}
    for row in rows:
        warehouse_id = row["warehouse_id"]
        entry = totals.get(warehouse_id)
        if entry is None:
            entry = totals[warehouse_id] = {
                "warehouse_name": row["warehouse_name"],
                "sku_count": 0,
                "total_units": 0,
                "total_stock_value_cents": 0,
            }
        entry["sku_count"] += 1
        entry["total_units"] += row["quantity_units"]
        entry["total_stock_value_cents"] += row["stock_value_cents"]
    return totals
