import json
import unittest

from stock_report.reports import low_stock_rows, warehouse_totals


PRODUCTS = [
    {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 5},
    {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 100, "reorder_point_units": 2},
]


def row(sku, warehouse_id, quantity, cost, reorder, name="Widget"):
    return {
        "sku": sku,
        "product_name": name,
        "warehouse_id": warehouse_id,
        "warehouse_name": "North" if warehouse_id == "N" else "South",
        "quantity_units": quantity,
        "movement_count": 1,
        "unit_cost_cents": cost,
        "stock_value_cents": quantity * cost,
        "reorder_point_units": reorder,
    }


class LowStockTests(unittest.TestCase):
    def test_includes_only_rows_strictly_below_reorder_point(self):
        rows = [
            row("A", "N", 4, 50, 5),  # 4 < 5 -> low
            row("A", "S", 5, 50, 5),  # 5 == 5 -> not low
            row("B", "N", 1, 100, 2, "Gadget"),  # 1 < 2 -> low
            row("B", "S", 9, 100, 2, "Gadget"),  # not low
        ]
        low = low_stock_rows(rows)
        self.assertEqual([(r["sku"], r["warehouse_id"]) for r in low], [("A", "N"), ("B", "N")])

    def test_entry_has_exactly_the_six_required_fields(self):
        low = low_stock_rows([row("A", "N", 1, 50, 5)])
        self.assertEqual(
            list(low[0]),
            ["sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "reorder_point_units"],
        )
        self.assertEqual(low[0]["quantity_units"], 1)
        self.assertEqual(low[0]["reorder_point_units"], 5)

    def test_uses_row_reorder_point_not_product_default(self):
        # Policy-resolved row values drive the filter.
        rows = [row("A", "N", 4, 50, 3)]
        self.assertEqual(low_stock_rows(rows), [])

    def test_inventory_order_is_retained(self):
        rows = [
            row("B", "N", 0, 100, 2, "Gadget"),
            row("A", "S", 1, 50, 5),
            row("A", "N", 2, 50, 5),
        ]
        self.assertEqual(
            [(r["sku"], r["warehouse_id"]) for r in low_stock_rows(rows)],
            [("B", "N"), ("A", "S"), ("A", "N")],
        )

    def test_negative_quantity_counts_as_low(self):
        self.assertEqual(len(low_stock_rows([row("B", "S", -3, 100, 2, "Gadget")])), 1)

    def test_empty_input(self):
        self.assertEqual(low_stock_rows([]), [])


class WarehouseTotalsTests(unittest.TestCase):
    def test_groups_by_warehouse_and_sums(self):
        rows = [
            row("A", "N", 4, 50, 5),
            row("B", "N", 6, 100, 2, "Gadget"),
            row("A", "S", 2, 50, 5),
        ]
        self.assertEqual(
            warehouse_totals(rows),
            {
                "N": {
                    "warehouse_name": "North",
                    "sku_count": 2,
                    "total_units": 10,
                    "total_stock_value_cents": 800,
                },
                "S": {
                    "warehouse_name": "South",
                    "sku_count": 1,
                    "total_units": 2,
                    "total_stock_value_cents": 100,
                },
            },
        )

    def test_empty_input_returns_empty_mapping(self):
        self.assertEqual(warehouse_totals([]), {})

    def test_json_serializable(self):
        totals = warehouse_totals([row("A", "N", 1, 50, 5)])
        self.assertEqual(json.loads(json.dumps(totals))["N"]["total_units"], 1)


if __name__ == "__main__":
    unittest.main()
