"""Static admission checks for the StateForge task data package."""

import json
from collections import Counter
from pathlib import Path
import unittest


PROJECT_DIR = Path(__file__).resolve().parents[1]
TASKS_DIR = PROJECT_DIR / "tasks"
CASES_DIR = TASKS_DIR / "cases"
PRIVATE_DIR = TASKS_DIR / "private"
EXPECTED_SPLITS = Counter({"development": 2, "validation": 4})


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def message_text(message):
    if isinstance(message, str):
        return message
    return str(message.get("content", "")) if isinstance(message, dict) else ""


class FixtureStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case_dirs = sorted(path for path in CASES_DIR.iterdir() if path.is_dir())
        cls.cases = {
            path.name: read_json(path / "case.json") for path in cls.case_dirs
        }
        cls.oracles = {
            case_id: read_json(PRIVATE_DIR / case_id / "oracle.json")
            for case_id in cls.cases
        }

    def test_development_and_validation_split_counts(self):
        counts = Counter(case["split"] for case in self.cases.values())
        self.assertEqual(counts, EXPECTED_SPLITS)

    def test_each_case_has_frozen_four_or_five_turn_contract(self):
        for case_id, case in self.cases.items():
            with self.subTest(case=case_id):
                self.assertEqual(case["case_id"], case_id)
                self.assertEqual(case["initial_workspace"], "initial")
                self.assertTrue(case["clean_prompt"].strip())
                messages = case["messages"]
                self.assertIn(len(messages), (4, 5))
                self.assertTrue(all(message_text(item).strip() for item in messages))
                self.assertTrue((CASES_DIR / case_id / "initial" / "README.md").is_file())
                self.assertTrue(any((CASES_DIR / case_id / "initial" / "tests").rglob("test_*.py")))

    def test_future_script_and_clean_prompt_stay_out_of_initial_workspace(self):
        for case_id, case in self.cases.items():
            initial = CASES_DIR / case_id / "initial"
            self.assertFalse((initial / "case.json").exists())
            self.assertFalse((initial / "private").exists())
            withheld = [case["clean_prompt"]] + [
                message_text(message) for message in case["messages"][1:-1]
            ]
            for path in initial.rglob("*"):
                if not path.is_file():
                    continue
                try:
                    contents = path.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                for text in withheld:
                    self.assertNotIn(text, contents, str(path))

    def test_private_oracle_tracks_every_message_and_real_changes(self):
        observed_ops = set()
        for case_id, case in self.cases.items():
            oracle = self.oracles[case_id]
            states = oracle["turn_states"]
            with self.subTest(case=case_id):
                self.assertEqual(len(states), len(case["messages"]))
                self.assertGreaterEqual(len(oracle["final_goal_ids"]), 4)
                for index in range(1, len(states) - 1):
                    edits = states[index].get("edits", [])
                    self.assertGreaterEqual(len(edits), 2)
                    observed_ops.update(edit["op"] for edit in edits)
        self.assertTrue({"ADD", "DELETE", "REPLACE"} <= observed_ops)

    def test_private_reference_checks_and_mutants_exist(self):
        for case_id in self.cases:
            private_case = PRIVATE_DIR / case_id
            with self.subTest(case=case_id):
                self.assertTrue((private_case / "checks.py").is_file())
                self.assertTrue((private_case / "reference").is_dir())
                manifest = read_json(private_case / "mutants" / "manifest.json")
                self.assertGreaterEqual(len(manifest), 1)
                for mutant in manifest:
                    overlay = private_case / mutant["overlay"]
                    self.assertTrue(overlay.is_dir())
                    self.assertTrue(mutant["expected_failed"])


if __name__ == "__main__":
    unittest.main()
