import unittest

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals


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


class LowStockTests(unittest.TestCase):
    def test_below_reorder_point_is_included(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, MOVES)
        low = low_stock_rows(rows, PRODUCTS)
        self.assertEqual([(row["sku"], row["warehouse_id"]) for row in low], [("A", "N"), ("B", "N")])


class WarehouseTotalsTests(unittest.TestCase):
    def test_totals_use_inventory_rows(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, MOVES)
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
