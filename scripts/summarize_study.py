"""Produce report statistics from the complete frozen study matrix.

This is an offline artifact analysis. It never launches a model, retries a
run, or enforces a spending limit. Missing observations are reported as errors
instead of silently being converted to zeros.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean, median

from analyze_results import summarize


HARNESS = ("pi", "openclaw", "dsh", "claude")
VALIDATION = ("config_router", "event_ledger", "ticket_router", "stock_report")
DEVELOPMENT = ("orders_export", "release_manifest")
ROLES = ("agent", "tracker", "recap")


def enriched(row):
    value = dict(row)
    for field in ("calls", "input_tokens", "output_tokens", "cached_tokens", "reasoning_tokens_reported"):
        value["total_" + field] = sum(row.get(role + "_" + field, 0) for role in ROLES)
    return value


def describe(rows):
    fields = ("total_calls", "total_input_tokens", "total_output_tokens", "total_cached_tokens",
              "seconds", "tool_calls", "agent_max_input_tokens", "tracker_errors")
    answer = {"episodes":len(rows), "complete":sum(bool(row["complete"]) for row in rows),
              "completion_rate":mean(bool(row["complete"]) for row in rows),
              "macro_check_score":mean(row["score"] for row in rows),
              "passed_checks":sum(row["passed"] for row in rows),
              "total_checks":sum(row["total"] for row in rows)}
    for field in fields:
        answer[field + "_sum"] = sum(row.get(field, 0) for row in rows)
        answer[field + "_mean"] = mean(row.get(field, 0) for row in rows)
        answer[field + "_median"] = median(row.get(field, 0) for row in rows)
    for role in ROLES:
        answer[role] = {field:sum(row.get(role + "_" + field, 0) for row in rows)
                        for field in ("calls", "input_tokens", "output_tokens", "cached_tokens",
                                      "reasoning_tokens_reported", "reasoning_usage_calls", "usage_reported_calls")}
    return answer


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=root)
    args = parser.parse_args()
    root = args.root.resolve()
    expected = {}
    for name in ("discovery-native", "development-methods", "validation"):
        jobs = json.loads((root / "experiments" / (name + ".json")).read_text(encoding="utf-8-sig"))
        for job in jobs:
            if job["run_id"] in expected:
                raise ValueError("Duplicated planned run ID")
            expected[job["run_id"]] = job
    rows = [enriched(row) for row in json.loads((root/"analysis"/"episodes.json").read_text(encoding="utf-8-sig"))]
    lookup = {row["run_id"]:row for row in rows}
    if set(lookup) != set(expected):
        raise ValueError(f"Study matrix mismatch: missing={sorted(set(expected)-set(lookup))}, extra={sorted(set(lookup)-set(expected))}")
    for identifier, row in lookup.items():
        job = expected[identifier]
        if row["status"] != "completed" or "complete" not in row:
            raise ValueError(f"Incomplete or ungraded record: {identifier}")
        if any(row[key] != job[source] for key, source in (("case_id","case"),("harness","harness"),("method","method"),("condition","condition"))):
            raise ValueError(f"Record identity mismatch: {identifier}")
    results = {"main":describe(rows), "by_phase_method":{}, "validation_by_harness":{}, "orders_controls":{}, "pairs":[]}
    for phase, cases in (("development",DEVELOPMENT),("validation",VALIDATION)):
        for method in ("native", "stateforge"):
            selected = [row for row in rows if row["case_id"] in cases and row["method"] == method and row["condition"] == "drift"]
            results["by_phase_method"][phase + ":" + method] = describe(selected)
    for harness in HARNESS:
        results["validation_by_harness"][harness] = {}
        for method in ("native", "stateforge"):
            selected = [row for row in rows if row["case_id"] in VALIDATION and row["harness"] == harness and row["method"] == method]
            results["validation_by_harness"][harness][method] = describe(selected)
        results["orders_controls"][harness] = {row["method"]+":"+row["condition"]:row for row in rows if row["case_id"] == "orders_export" and row["harness"] == harness}
        for case in (*DEVELOPMENT, *VALIDATION):
            pair = {row["method"]:row for row in rows if row["case_id"] == case and row["harness"] == harness and row["condition"] == "drift" and row["method"] in {"native", "stateforge"}}
            native, stateforge = pair["native"], pair["stateforge"]
            results["pairs"].append({"case_id":case, "harness":harness, "split":"validation" if case in VALIDATION else "development",
                                     "native_run":native["run_id"], "stateforge_run":stateforge["run_id"],
                                     "native_score":native["score"], "stateforge_score":stateforge["score"],
                                     "score_difference":stateforge["score"]-native["score"],
                                     "complete_difference":int(stateforge["complete"])-int(native["complete"]),
                                     **{field+"_ratio":stateforge[field]/native[field] if native[field] else None
                                        for field in ("total_calls", "total_input_tokens", "total_output_tokens", "seconds")}})
    transitions = json.loads((root/"analysis"/"state_transitions.json").read_text(encoding="utf-8-sig"))
    counts = Counter()
    for row in transitions:
        if row["run_id"] not in expected:
            raise ValueError("Unexpected state-transition episode")
        counts["attempted_turn_updates"] += 1
        counts["accepted_turn_updates" if row["accepted"] else "rejected_turn_updates"] += 1
        if row["accepted"]:
            for field in ("requirements_replaced", "requirements_removed", "derived_dependency_invalidations",
                          "other_invalidations", "rejected_annotations", "unsupported_active_support_refs"):
                counts[field] += row[field]
    results["state_transition_counts"] = dict(counts)
    checks = Counter({"episodes":0, "check_pairs":0, "retained_pass":0, "repaired":0, "regressed":0, "remained_failed":0})
    for row in rows:
        directory = root / "results" / row["run_id"]
        checkpoint = directory / "grade_after_change.json"
        if not checkpoint.exists():
            continue
        earlier = json.loads(checkpoint.read_text(encoding="utf-8"))
        final = json.loads((directory/"grade.json").read_text(encoding="utf-8"))
        before = {item["id"]:item["passed"] for item in earlier["checks"]}
        checks["episodes"] += 1
        for item in final["checks"]:
            old, new = before[item["id"]], item["passed"]
            checks["check_pairs"] += 1
            checks["retained_pass" if old and new else "repaired" if new else "regressed" if old else "remained_failed"] += 1
    results["neutral_final_turn"] = dict(checks)
    archives = []
    for pattern in ("research/protocol_v1/results/*/manifest.json", "research/quotation-validation/prototype/manifest.json", "research/quotation-boundary/prototype/manifest.json"):
        for path in sorted(root.glob(pattern)):
            item = enriched(summarize(path.parent))
            item["archive_path"] = str(path.parent.relative_to(root)).replace("\\", "/")
            archives.append(item)
    results["separate_diagnostic_episodes"] = archives
    if len(archives) != 10:
        raise ValueError(f"Expected the 8 protocol diagnostics and 2 method prototypes; found {len(archives)}")
    results["recorded_paid_episodes"] = len(rows)+len(archives)
    results["all_recorded_usage"] = {field:sum(row[field] for row in rows+archives) for field in ("total_calls", "total_input_tokens", "total_output_tokens", "total_cached_tokens")}
    output = root / "analysis" / "study_summary.json"
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"main_episodes":len(rows), "diagnostic_episodes":len(archives), "output":str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
