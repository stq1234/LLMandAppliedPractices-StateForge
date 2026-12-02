"""Run the hidden business checks for one fixture in isolated temporary copies."""

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path


TASKS_DIR = Path(__file__).resolve().parent
PRIVATE_DIR = TASKS_DIR / "private"


def _load_grader(case_id):
    grader_path = PRIVATE_DIR / case_id / "checks.py"
    if not grader_path.is_file():
        raise FileNotFoundError("private checks are missing for " + case_id)
    module_name = "stateforge_private_checks_" + case_id
    spec = importlib.util.spec_from_file_location(module_name, grader_path)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load private checks for " + case_id)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def evaluate_case(case_id, workspace):
    case_dir = TASKS_DIR / "cases" / case_id
    candidate = Path(workspace).resolve()
    if not case_dir.is_dir():
        raise ValueError("unknown case: " + case_id)
    if not candidate.is_dir():
        raise NotADirectoryError("workspace is not a directory: " + str(candidate))

    grader = _load_grader(case_id)
    specs = getattr(grader, "CHECKS", None)
    if not isinstance(specs, list) or not specs:
        raise ValueError("private grader must declare a nonempty CHECKS list")

    seen_ids = set()
    results = []
    for check in specs:
        check_id = check["id"]
        category = check["category"]
        if check_id in seen_ids:
            raise ValueError("duplicate hidden check id: " + check_id)
        seen_ids.add(check_id)
        passed = False
        detail = ""
        try:
            with tempfile.TemporaryDirectory(prefix="stateforge-check-") as temp_name:
                temp_root = Path(temp_name)
                isolated_workspace = temp_root / "workspace"
                shutil.copytree(
                    candidate,
                    isolated_workspace,
                    ignore=shutil.ignore_patterns(
                        "__pycache__", "*.pyc", ".pytest_cache", ".git"
                    ),
                )
                passed, detail = check["run"](isolated_workspace, temp_root)
        except Exception as error:
            detail = "{}: {}".format(type(error).__name__, error)
            passed = False
        results.append(
            {
                "id": check_id,
                "passed": bool(passed),
                "category": category,
                "detail": str(detail),
            }
        )

    passed_count = sum(1 for result in results if result["passed"])
    total = len(results)
    return {
        "case_id": case_id,
        "passed": passed_count,
        "total": total,
        "score": round(passed_count / total, 6),
        "complete": passed_count == total,
        "checks": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Evaluate one StateForge code fixture."
    )
    parser.add_argument("--case", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    result = evaluate_case(args.case, args.workspace)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    output_path.write_text(serialized, encoding="utf-8")
    sys.stdout.write(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
