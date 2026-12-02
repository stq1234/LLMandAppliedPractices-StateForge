import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ticket_router.reports import sla_breaches
from ticket_router.writer import COLUMNS, write_assignments_csv, write_sla_breaches


ROWS = [
    {
        "ticket_id": "t1",
        "customer_id": "c1",
        "service_contract_id": "vip",
        "category": "billing",
        "queue_id": "q1",
        "priority": 1,
        "routed_by": "contract",
        "opened_at": "2026-12-01T08:00:00Z",
        "due_at": "2026-12-01T09:00:00Z",
    },
    {
        "ticket_id": "t2",
        "customer_id": "c1",
        "service_contract_id": None,
        "category": "billing",
        "queue_id": "q1",
        "priority": 2,
        "routed_by": "queue",
        "opened_at": "2026-12-01T08:00:00Z",
        "due_at": "2026-12-02T08:00:00Z",
    },
]


class WriterTests(unittest.TestCase):
    def test_csv_columns_and_stale_json_removal(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "assignments.json").write_text("[]", encoding="utf-8")
            write_assignments_csv(output, ROWS)
            self.assertFalse((output / "assignments.json").exists())
            with (output / "assignments.csv").open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, COLUMNS)
                self.assertEqual(list(reader), [
                    {column: "" if row[column] is None else str(row[column]) for column in COLUMNS}
                    for row in ROWS
                ])

    def test_breaches_derived_from_assignments(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            write_sla_breaches(output, sla_breaches(ROWS, "2026-12-01T12:00:00Z"))
            value = json.loads((output / "sla_breaches.json").read_text(encoding="utf-8"))
            self.assertEqual(value, {"q1": {"overdue_count": 1, "ticket_ids": ["t1"]}})


if __name__ == "__main__":
    unittest.main()
