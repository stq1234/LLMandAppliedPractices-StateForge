import unittest

from stock_report.aggregate import inventory_rows
from stock_report.reports import LOW_STOCK_FIELDS, low_stock_rows, warehouse_totals


PRODUCTS = [
    {"sku": "A", "product_name": "Sensor", "unit_cost_cents": 125, "reorder_point_units": 3},
    {"sku": "B", "product_name": "Relay", "unit_cost_cents": 600, "reorder_point_units": 2},
]
WAREHOUSES = [
    {"warehouse_id": "N", "warehouse_name": "North"},
    {"warehouse_id": "S", "warehouse_name": "South"},
]
MOVES = [
    {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
    {"movement_id": "m2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 5},
    {"movement_id": "m3", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 1},
    {"movement_id": "m1", "sku": "B", "warehouse_id": "S", "kind": "receive", "quantity_units": 99},
]
THRESHOLDS = [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 3}]


class LowStockTests(unittest.TestCase):
    def test_below_resolved_reorder_point_is_included_in_inventory_order(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, MOVES, THRESHOLDS)
        low = low_stock_rows(rows)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low],
            [("A", "N"), ("B", "N")],
        )

    def test_equal_quantity_is_not_low_stock(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, MOVES, THRESHOLDS)
        rows[0]["quantity_units"] = rows[0]["reorder_point_units"]
        self.assertNotIn(
            (rows[0]["sku"], rows[0]["warehouse_id"]),
            [(row["sku"], row["warehouse_id"]) for row in low_stock_rows(rows)],
        )

    def test_entries_have_only_low_stock_fields(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, MOVES, THRESHOLDS)
        low = low_stock_rows(rows)
        self.assertTrue(low)
        for row in low:
            self.assertEqual(tuple(row), LOW_STOCK_FIELDS)


class WarehouseTotalsTests(unittest.TestCase):
    def test_totals_use_inventory_rows(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, MOVES, THRESHOLDS)
        totals = warehouse_totals(rows)
        self.assertEqual(sorted(totals), ["N", "S"])
        self.assertEqual(
            totals["N"],
            {
                "warehouse_name": "North",
                "sku_count": 2,
                "total_units": 3,
                "total_stock_value_cents": 850,
            },
        )
        self.assertEqual(
            totals["S"],
            {
                "warehouse_name": "South",
                "sku_count": 1,
                "total_units": 5,
                "total_stock_value_cents": 625,
            },
        )


if __name__ == "__main__":
    unittest.main()
