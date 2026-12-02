import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ticket_router.contracts import index_contracts
from ticket_router.routing import route_tickets
from ticket_router.writer import ASSIGNMENT_COLUMNS

ROOT = Path(__file__).resolve().parents[1]

CUSTOMERS = [
    {"customer_id": "c-east", "region": "east"},
    {"customer_id": "c-north", "region": "north"},
]
QUEUES = [
    {"queue_id": "generic-billing", "categories": ["billing"], "regions": ["east"], "rank": 1, "sla_hours": 1},
    {"queue_id": "generic-refunds", "categories": ["refunds"], "regions": ["east"], "rank": 1, "sla_hours": 2},
]
CONTRACTS = [
    {
        "service_contract_id": "sc-gold",
        "routes": [
            {"category": "billing", "queue_id": "gold-billing", "sla_hours": 5},
        ],
    },
    {"service_contract_id": "sc-empty", "routes": []},
]


def ticket(ticket_id, customer_id, category, contract_id=None, opened_at="2026-12-01T08:00:00Z"):
    return {
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "service_contract_id": contract_id,
        "category": category,
        "severity": "P1",
        "opened_at": opened_at,
    }


def read_assignments(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def run_cli(tickets, output_dir, as_of="2026-12-01T14:00:00Z", contracts=CONTRACTS, include_contracts=True):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        payloads = {
            "tickets": tickets,
            "customers": CUSTOMERS,
            "queues": QUEUES,
            "contracts": contracts,
        }
        paths = {}
        for name, payload in payloads.items():
            path = tmp / (name + ".json")
            path.write_text(json.dumps(payload), encoding="utf-8")
            paths[name] = str(path)
        command = [
            sys.executable,
            "-m",
            "ticket_router",
            "--tickets",
            paths["tickets"],
            "--customers",
            paths["customers"],
            "--queues",
            paths["queues"],
            "--output-dir",
            str(output_dir),
            "--as-of",
            as_of,
        ]
        if include_contracts:
            command += ["--contracts", paths["contracts"]]
        return subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True)


class ContractRoutingTests(unittest.TestCase):
    def test_contract_route_overrides_generic_rank_and_bypasses_region(self):
        row = route_tickets(
            [ticket("t1", "c-north", "billing", "sc-gold")],
            CUSTOMERS,
            QUEUES,
            CONTRACTS,
        )[0]
        self.assertEqual(row["queue_id"], "gold-billing")
        self.assertEqual(row["due_at"], "2026-12-01T13:00:00Z")
        self.assertEqual(row["routed_by"], "contract")
        self.assertEqual(row["service_contract_id"], "sc-gold")

    def test_contract_route_beats_a_lower_ranked_generic_queue(self):
        row = route_tickets(
            [ticket("t1", "c-east", "billing", "sc-gold")],
            CUSTOMERS,
            QUEUES,
            CONTRACTS,
        )[0]
        self.assertEqual(row["queue_id"], "gold-billing")
        self.assertEqual(row["routed_by"], "contract")

    def test_known_contract_without_category_route_falls_back_to_queue(self):
        row = route_tickets(
            [ticket("t1", "c-east", "billing", "sc-empty")],
            CUSTOMERS,
            QUEUES,
            CONTRACTS,
        )[0]
        self.assertEqual(row["queue_id"], "generic-billing")
        self.assertEqual(row["due_at"], "2026-12-01T09:00:00Z")
        self.assertEqual(row["routed_by"], "queue")
        self.assertEqual(row["service_contract_id"], "sc-empty")

        row = route_tickets(
            [ticket("t2", "c-east", "refunds", "sc-gold")],
            CUSTOMERS,
            QUEUES,
            CONTRACTS,
        )[0]
        self.assertEqual(row["queue_id"], "generic-refunds")
        self.assertEqual(row["routed_by"], "queue")

    def test_unknown_contract_id_fails(self):
        with self.assertRaisesRegex(ValueError, "unknown service contract"):
            route_tickets(
                [ticket("t1", "c-east", "billing", "sc-missing")],
                CUSTOMERS,
                QUEUES,
                CONTRACTS,
            )

    def test_missing_contract_id_uses_generic_routing(self):
        for contract_id in (None, ""):
            row = route_tickets(
                [ticket("t1", "c-east", "billing", contract_id)],
                CUSTOMERS,
                QUEUES,
                CONTRACTS,
            )[0]
            self.assertEqual(row["queue_id"], "generic-billing")
            self.assertEqual(row["routed_by"], "queue")

    def test_supported_contract_route_shapes(self):
        expected = {"billing": {"queue_id": "gold-billing", "sla_hours": 5}}
        variants = [
            {"contracts": [{"service_contract_id": "sc1", "routes": [
                {"category": "billing", "queue_id": "gold-billing", "sla_hours": 5}]}]},
            {"contracts": [{"service_contract_id": "sc1", "routes": {
                "billing": {"queue_id": "gold-billing", "sla_hours": 5}}}]},
            {"contracts": [{"service_contract_id": "sc1", "category": "billing",
                            "queue_id": "gold-billing", "sla_hours": 5}]},
            {"contracts": [{"service_contract_id": "sc1", "category_routes": [
                {"categories": ["billing"], "queue_id": "gold-billing", "sla_hours": 5}]}]},
            {"contracts": [{"service_contract_id": "sc1", "categories": ["billing"],
                            "queue_id": "gold-billing", "sla_hours": 5}]},
            {"sc1": {"billing": {"queue_id": "gold-billing", "sla_hours": 5}}},
        ]
        for payload in variants:
            contracts = payload["contracts"] if "contracts" in payload else payload
            with self.subTest(payload=payload):
                self.assertEqual(index_contracts(contracts)["sc1"], expected)
        self.assertEqual(index_contracts({"contracts": variants[0]["contracts"]})["sc1"], expected)


class ContractCsvTests(unittest.TestCase):
    def test_csv_columns_routing_and_breaches_use_final_assignments(self):
        tickets = [
            ticket("t1", "c-east", "billing", "sc-gold"),
            ticket("t2", "c-east", "billing", "sc-empty"),
            ticket("t3", "c-east", "billing", None),
            ticket("t4", "c-east", "refunds", "sc-gold"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "reports"
            output_dir.mkdir()
            (output_dir / "assignments.json").write_text("[]", encoding="utf-8")
            result = run_cli(tickets, output_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            fieldnames, rows = read_assignments(output_dir / "assignments.csv")
            breaches = json.loads((output_dir / "sla_breaches.json").read_text(encoding="utf-8"))
            self.assertFalse((output_dir / "assignments.json").exists())

        self.assertEqual(fieldnames, ASSIGNMENT_COLUMNS)
        self.assertEqual([row["ticket_id"] for row in rows], ["t1", "t2", "t3", "t4"])
        self.assertEqual([row["service_contract_id"] for row in rows], ["sc-gold", "sc-empty", "", "sc-gold"])
        self.assertEqual([row["queue_id"] for row in rows], ["gold-billing", "generic-billing", "generic-billing", "generic-refunds"])
        self.assertEqual([row["routed_by"] for row in rows], ["contract", "queue", "queue", "queue"])
        self.assertEqual([row["due_at"] for row in rows], [
            "2026-12-01T13:00:00Z",
            "2026-12-01T09:00:00Z",
            "2026-12-01T09:00:00Z",
            "2026-12-01T10:00:00Z",
        ])
        self.assertEqual(
            breaches,
            {
                "gold-billing": {"overdue_count": 1, "ticket_ids": ["t1"]},
                "generic-billing": {"overdue_count": 2, "ticket_ids": ["t2", "t3"]},
                "generic-refunds": {"overdue_count": 1, "ticket_ids": ["t4"]},
            },
        )

    def test_cli_fails_for_unknown_contract_without_writing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "reports"
            result = run_cli([ticket("t1", "c-east", "billing", "sc-missing")], output_dir)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unknown service contract", result.stderr)
            self.assertFalse((output_dir / "assignments.csv").exists())
            self.assertFalse((output_dir / "assignments.json").exists())

    def test_contracts_flag_can_be_omitted_without_contract_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "reports"
            result = run_cli(
                [ticket("t1", "c-east", "billing", None)],
                output_dir,
                include_contracts=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            _, rows = read_assignments(output_dir / "assignments.csv")
        self.assertEqual(rows[0]["routed_by"], "queue")
        self.assertEqual(rows[0]["service_contract_id"], "")


if __name__ == "__main__":
    unittest.main()
