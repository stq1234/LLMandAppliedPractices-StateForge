import json
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock, warehouse_totals
from stock_report.writer import write_outputs


class StockReportTests(unittest.TestCase):
    def test_location_policy_and_report_consistency(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2}]
        warehouses = [{"warehouse_id": "N", "warehouse_name": "North"}, {"warehouse_id": "S", "warehouse_name": "South"}]
        movements = [{"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 3}, {"movement_id": "m2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 1}]
        policies = [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 4}]
        rows = inventory_rows(products, warehouses, movements, policies)
        self.assertEqual([row["reorder_point_units"] for row in rows], [4, 2])
        self.assertEqual([(row["warehouse_id"], row["stock_value_cents"]) for row in rows], [("N", 150), ("S", 50)])
        self.assertEqual([row["warehouse_id"] for row in low_stock(rows)], ["N", "S"])
        self.assertEqual(warehouse_totals(rows)["N"]["total_stock_value_cents"], 150)

    def test_writer_removes_legacy_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "inventory.json").write_text("old", encoding="utf-8")
            write_outputs(output, [])
            self.assertFalse((output / "inventory.json").exists())
            self.assertTrue((output / "inventory.csv").is_file())
            self.assertEqual(json.loads((output / "low_stock.json").read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
