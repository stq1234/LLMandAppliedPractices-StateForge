"""Report builders derived from the final inventory rows."""

CSV_FIELDS = (
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "movement_count",
    "unit_cost_cents",
    "stock_value_cents",
    "reorder_point_units",
)

INVENTORY_JSON = "inventory.json"
INVENTORY_CSV = "inventory.csv"
LOW_STOCK_JSON = "low_stock.json"
WAREHOUSE_TOTALS_JSON = "warehouse_totals.json"


def low_stock_rows(rows):
    """Return the inventory rows whose quantity is below their reorder point.

    *rows* must already carry the resolved ``reorder_point_units``. The
    comparison is strict: equal to the reorder point is not low stock, and
    rows without a reorder point are never low stock.
    """
    result = []
    for row in rows:
        point = row.get("reorder_point_units")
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
