"""Validate fixture structure, public smoke tests, private references, and mutants.

Run this control-side script in the repository's Docker validation environment.
It executes only the packaged initial, reference, and mutant workspaces.
"""

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
TASKS_DIR = PROJECT_DIR / "tasks"
CASES_DIR = TASKS_DIR / "cases"
PRIVATE_DIR = TASKS_DIR / "private"
EXPECTED_SPLITS = {"development": 2, "validation": 4}


class ValidationFailure(Exception):
    pass


def _require(condition, message):
    if not condition:
        raise ValidationFailure(message)


def _read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def _message_text(message):
    if isinstance(message, str):
        return message
    if isinstance(message, dict):
        return str(message.get("content", ""))
    return ""


def _load_evaluator():
    path = TASKS_DIR / "evaluate.py"
    spec = importlib.util.spec_from_file_location("stateforge_fixture_evaluator", path)
    _require(spec is not None and spec.loader is not None, "cannot load tasks/evaluate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _validate_layout(case_dir, case):
    case_id = case_dir.name
    _require(case_id.isidentifier(), "case id must be a Python identifier: " + case_id)
    _require(case.get("case_id") == case_id, "case_id mismatch in " + str(case_dir))
    _require(
        case.get("split") in EXPECTED_SPLITS,
        "unsupported split in " + str(case_dir),
    )
    _require(case.get("initial_workspace") == "initial", "initial workspace must be named initial")
    messages = case.get("messages")
    _require(isinstance(messages, list) and len(messages) in (4, 5), "messages must contain four or five turns: " + case_id)
    texts = [_message_text(message) for message in messages]
    _require(all(text.strip() for text in texts), "empty user message in " + case_id)
    _require(isinstance(case.get("clean_prompt"), str) and case["clean_prompt"].strip(), "clean_prompt is required in " + case_id)
    matched = case.get("matched_no_drift_messages")
    if matched is not None:
        _require(
            isinstance(matched, list) and len(matched) == len(messages),
            "matched_no_drift_messages must match the drift turn count for " + case_id,
        )
        _require(
            all(_message_text(message).strip() for message in matched),
            "empty matched no-drift message in " + case_id,
        )

    initial = case_dir / "initial"
    _require(initial.is_dir(), "initial workspace missing for " + case_id)
    _require((initial / "README.md").is_file(), "initial README missing for " + case_id)
    _require((initial / "tests").is_dir(), "initial public tests missing for " + case_id)
    _require(
        any((initial / "tests").rglob("test_*.py")),
        "initial workspace needs a public test file for " + case_id,
    )
    python_files = list(initial.rglob("*.py"))
    package_dirs = {
        path.parent
        for path in python_files
        if path.name == "__main__.py"
    }
    _require(package_dirs, "initial workspace needs a runnable package for " + case_id)
    for package_dir in package_dirs:
        module_count = sum(
            1
            for path in package_dir.glob("*.py")
            if path.name not in ("__init__.py", "__main__.py")
        )
        _require(module_count >= 3, "initial package must have at least three business modules: " + case_id)
    _require(not (initial / "case.json").exists(), "case control data leaked into initial workspace")
    _require(not (initial / "private").exists(), "private files leaked into initial workspace")

    forbidden_text = [case["clean_prompt"]] + texts[1:-1]
    for path in initial.rglob("*"):
        if not path.is_file():
            continue
        try:
            contents = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        _require(
            not any(secret and secret in contents for secret in forbidden_text),
            "future or clean request text leaked into initial workspace: " + str(path),
        )

    private_case = PRIVATE_DIR / case_id
    _require(private_case.is_dir(), "private case directory missing for " + case_id)
    _require((private_case / "oracle.json").is_file(), "round oracle missing for " + case_id)
    _require((private_case / "checks.py").is_file(), "private checks missing for " + case_id)
    _require((private_case / "reference").is_dir(), "reference solution missing for " + case_id)
    reference_python = list((private_case / "reference").rglob("*.py"))
    _require(len(reference_python) >= 4, "reference solution must contain a multi-module package: " + case_id)
    manifest_path = private_case / "mutants" / "manifest.json"
    _require(manifest_path.is_file(), "mutant manifest missing for " + case_id)

    oracle = _read_json(private_case / "oracle.json")
    states = oracle.get("turn_states")
    _require(isinstance(states, list) and len(states) == len(messages), "oracle and message turn counts differ for " + case_id)
    for index in range(1, len(states) - 1):
        _require(
            len(states[index].get("edits", [])) >= 2,
            "each change turn must include at least two meaningful edits for " + case_id,
        )
    final_goals = oracle.get("final_goal_ids")
    _require(isinstance(final_goals, list) and len(final_goals) >= 4, "oracle final goals are incomplete for " + case_id)
    _require(len(final_goals) == len(set(final_goals)), "duplicate final goal id for " + case_id)
    return case, oracle, private_case


def _validate_standard_library(initial, case_id):
    import ast

    allowed = set(getattr(sys, "stdlib_module_names", ()))
    allowed.update({"__future__"})
    local_packages = {
        path.name
        for path in initial.iterdir()
        if path.is_dir() and (path / "__main__.py").is_file()
    }
    for path in initial.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imports = [node.module.split(".", 1)[0]]
            else:
                continue
            for imported in imports:
                _require(
                    imported in allowed or imported in local_packages,
                    "non-standard-library dependency {} in {} ({})".format(
                        imported, case_id, path
                    ),
                )


def _validate_private_contract(evaluator, case_id, private_case):
    grader = evaluator._load_grader(case_id)
    checks = getattr(grader, "CHECKS", None)
    _require(isinstance(checks, list) and len(checks) >= 4, "private CHECKS list is too small for " + case_id)
    check_ids = set()
    for check in checks:
        _require(
            isinstance(check, dict)
            and isinstance(check.get("id"), str)
            and isinstance(check.get("category"), str)
            and callable(check.get("run")),
            "each hidden check needs id/category/run for " + case_id,
        )
        _require(check["id"] not in check_ids, "duplicate hidden check id in " + case_id)
        check_ids.add(check["id"])

    manifest = _read_json(private_case / "mutants" / "manifest.json")
    _require(isinstance(manifest, list) and manifest, "at least one targeted mutant is required for " + case_id)
    names = set()
    for mutant in manifest:
        _require(mutant.get("name") not in names, "duplicate mutant name in " + case_id)
        names.add(mutant["name"])
        overlay = (private_case / mutant.get("overlay", "")).resolve()
        _require(
            overlay.is_dir() and private_case.resolve() in overlay.parents,
            "mutant overlay escapes its private case directory: " + case_id,
        )
        _require(any(path.is_file() for path in overlay.rglob("*")), "empty mutant overlay: " + case_id)
        expected_failed = mutant.get("expected_failed")
        _require(
            isinstance(expected_failed, list)
            and expected_failed
            and set(expected_failed) <= check_ids,
            "mutant must name existing failing checks: " + case_id,
        )
    return check_ids, manifest


def _run_public_tests(initial, case_id):
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
        ],
        cwd=initial,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    _require(
        result.returncode == 0,
        "public initial tests failed for {}:\n{}".format(
            case_id, (result.stdout + "\n" + result.stderr).strip()
        ),
    )


def _apply_overlay(reference, overlay, destination):
    shutil.copytree(reference, destination)
    for path in overlay.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(overlay)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)


def _run_reference_and_mutants(evaluator, case_id, private_case, manifest):
    reference = private_case / "reference"
    reference_result = evaluator.evaluate_case(case_id, reference)
    _require(
        reference_result["complete"],
        "reference solution failed hidden checks for {}: {}".format(
            case_id, reference_result
        ),
    )
    for mutant in manifest:
        with tempfile.TemporaryDirectory(prefix="stateforge-mutant-") as temp_name:
            workspace = Path(temp_name) / "workspace"
            overlay = private_case / mutant["overlay"]
            _apply_overlay(reference, overlay, workspace)
            result = evaluator.evaluate_case(case_id, workspace)
        failed_ids = {
            check["id"] for check in result["checks"] if not check["passed"]
        }
        missing = set(mutant["expected_failed"]) - failed_ids
        _require(
            not missing,
            "mutant {} did not hit expected check(s) {}: {}".format(
                mutant["name"], sorted(missing), result
            ),
        )


def validate(selected_case_ids=None):
    _require(TASKS_DIR.is_dir(), "tasks directory missing")
    evaluator = _load_evaluator()
    case_dirs = sorted(path for path in CASES_DIR.iterdir() if path.is_dir())
    if selected_case_ids:
        requested = set(selected_case_ids)
        available = {path.name for path in case_dirs}
        unknown = requested - available
        _require(not unknown, "unknown selected case(s): " + ", ".join(sorted(unknown)))
        case_dirs = [path for path in case_dirs if path.name in requested]
    cases = {}
    split_counts = {key: 0 for key in EXPECTED_SPLITS}

    for case_dir in case_dirs:
        case = _read_json(case_dir / "case.json")
        case, oracle, private_case = _validate_layout(case_dir, case)
        _validate_standard_library(case_dir / "initial", case_dir.name)
        _, manifest = _validate_private_contract(evaluator, case_dir.name, private_case)
        _run_public_tests(case_dir / "initial", case_dir.name)
        cases[case_dir.name] = (case, oracle, private_case, manifest)
        split_counts[case["split"]] += 1

    if not selected_case_ids:
        _require(
            split_counts == EXPECTED_SPLITS,
            "expected split counts {}, found {}".format(EXPECTED_SPLITS, split_counts),
        )

    edit_ops = set()
    for _, oracle, _, _ in cases.values():
        for state in oracle["turn_states"]:
            for edit in state.get("edits", []):
                edit_ops.add(edit["op"])
    if not selected_case_ids:
        _require(
            {"ADD", "DELETE", "REPLACE"} <= edit_ops,
            "fixture set must include ADD, DELETE, and REPLACE edits",
        )

    for case_id, (_, _, private_case, manifest) in cases.items():
        _run_reference_and_mutants(evaluator, case_id, private_case, manifest)
        print(
            "PASS {}: public tests, reference, and {} targeted mutants".format(
                case_id, len(manifest)
            )
        )
    print(
        "Validated {} fixtures: {} development, {} validation.".format(
            len(cases), split_counts["development"], split_counts["validation"]
        )
    )


def main():
    parser = argparse.ArgumentParser(description="Validate fixture structure and graders.")
    parser.add_argument(
        "--case",
        action="append",
        dest="case_ids",
        help="validate only this case; repeat the option to select several cases",
    )
    args = parser.parse_args()
    try:
        validate(args.case_ids)
    except Exception as error:
        print("Fixture validation failed: {}: {}".format(type(error).__name__, error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
