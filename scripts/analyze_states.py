"""Describe saved StateForge transitions; this never calls a model or grades code.

Counts describe structural operations, not semantic correctness. A rejected
annotation is distinct from a failed requirement transaction.
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path


def write_table(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.with_suffix(".json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if rows:
        keys = list(dict.fromkeys(k for row in rows for k in row))
        with path.with_suffix(".csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)


def analyze(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    identity = {"run_id":directory.name, **{key:manifest[key] for key in ("case_id", "harness", "method", "condition")}}
    turns, details = [], []
    with (directory / "events.jsonl").open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            event = json.loads(line)
            if event["kind"] not in {"state_update", "tracker_error"}:
                continue
            if event["kind"] == "tracker_error":
                turns.append({**identity, "turn":event["turn"], "event_line":line_number, "accepted":False, "error":event.get("error", "")})
                continue
            state = event["state"]
            causes = Counter(item.get("cause", "") for item in state["invalidated"])
            rejects = Counter(item["reason"] for item in state["rejected_annotations"])
            active_refs = {f'{item["id"]}@{item["version"]}' for collection in (state["requirements"], state["derived"]) for item in collection.values()}
            unsupported = [(item["id"], reference) for item in state["derived"].values() for reference in item["supports"] if reference not in active_refs]
            row = {
                **identity, "turn":event["turn"], "event_line":line_number, "accepted":True,
                "revision":state["revision"], "requirements":len(state["requirements"]),
                "derived":len(state["derived"]), "observations_cumulative":len(state["observations"]),
                "requirements_replaced":causes["user_replaced"], "requirements_removed":causes["user_removed"],
                "derived_dependency_invalidations":sum(count for cause, count in causes.items() if cause.startswith("depends_on:")),
                "other_invalidations":sum(count for cause, count in causes.items() if cause not in {"user_replaced", "user_removed"} and not cause.startswith("depends_on:")),
                "pending_review":sum(item["status"] == "needs_review" for item in state["needs_review"]),
                "observed_checked":sum(item["status"] == "observed_checked" for item in state["needs_review"]),
                "open_questions":len(state["open_questions"]),
                "rejected_annotations":len(state["rejected_annotations"]),
                "rejected_quotation":rejects["unsupported_quotation"],
                "unsupported_active_support_refs":len(unsupported),
            }
            turns.append(row)
            details.append({**identity, "turn":event["turn"], "event_line":line_number,
                            "invalidated":state["invalidated"], "rejected_annotations":state["rejected_annotations"],
                            "needs_review":state["needs_review"], "unsupported_active_support_refs":unsupported})
    return turns, details


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows, details = [], []
    for manifest_path in sorted(args.results.glob("*/manifest.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["status"] != "completed" or manifest["method"] != "stateforge":
            continue
        new_rows, new_details = analyze(manifest_path.parent)
        rows.extend(new_rows)
        details.extend(new_details)
    write_table(args.output / "state_transitions", rows)
    (args.output / "state_transition_details.json").write_text(json.dumps(details, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"completed_episodes":len({row["run_id"] for row in rows}), "transition_records":len(rows)}))


if __name__ == "__main__":
    main()
