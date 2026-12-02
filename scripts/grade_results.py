"""Grade finished episodes in a Docker evaluation container.

The grading process has the private tests. Agent containers never mount them.
Existing grades are reused unless --replace is explicitly requested.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    if not Path("/.dockerenv").exists():
        raise SystemExit("Run hidden evaluation inside Docker")
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("/results"))
    parser.add_argument("--tasks", type=Path, default=Path("/tasks"))
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    for manifest_path in sorted(args.results.glob("*/manifest.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        directory = manifest_path.parent
        if manifest["status"] != "completed":
            continue
        checkpoints = [("final", directory / "final_workspace", directory / "grade.json")]
        # In the frozen four-turn drift scripts the complete business goal is
        # established in turn 3; turn 4 is a neutral completion request.
        if manifest.get("condition") == "drift" and (directory / "snapshots" / "turn03").is_dir():
            checkpoints.append(("after_change", directory / "snapshots" / "turn03", directory / "grade_after_change.json"))
        for stage, workspace, grade_path in checkpoints:
            if grade_path.exists() and not args.replace:
                continue
            process = subprocess.run([
                sys.executable, str(args.tasks / "evaluate.py"), "--case", manifest["case_id"],
                "--workspace", str(workspace), "--output", str(grade_path),
            ], text=True, capture_output=True)
            if process.returncode:
                print(process.stderr, file=sys.stderr)
                raise SystemExit(process.returncode)
            grade = json.loads(grade_path.read_text(encoding="utf-8"))
            print(json.dumps({"run_id":directory.name, "stage":stage, "passed":grade["passed"], "total":grade["total"], "complete":grade["complete"]}), flush=True)


if __name__ == "__main__":
    main()
