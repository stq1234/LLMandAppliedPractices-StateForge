#!/usr/bin/env python3
"""Summarize saved per-turn traces, usage, and patch line counts offline."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path, PurePosixPath
import sys


PROJECT = Path(__file__).resolve().parents[1]
EXPECTED_RUNS = 60
CATEGORIES = ("implementation_py", "tests", "docs", "data_input", "other_artifacts")
ROLE_METRICS = ("input_tokens", "output_tokens", "cached_tokens", "reasoning_tokens")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_results import payloads, response_stats  # noqa: E402


def turn_number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 and str(value).strip() in (str(number), f"{number}.0") else None


def event_objects(event):
    if event.get("kind") == "agent_response":
        body = event.get("body")
        if isinstance(body, str):
            return [obj for obj in payloads(body) if isinstance(obj, dict)]
        return [body] if isinstance(body, dict) else []
    response = event.get("response")
    if isinstance(response, dict):
        return [response]
    if isinstance(response, str):
        return [obj for obj in payloads(response) if isinstance(obj, dict)]
    return []


def cache_read_reported(objects):
    """Distinguish an explicitly reported zero from an absent cache field."""
    for obj in objects:
        message = obj.get("message") if isinstance(obj.get("message"), dict) else {}
        usage = obj.get("usage") or message.get("usage") or {}
        if not isinstance(usage, dict):
            continue
        prompt_details = usage.get("prompt_tokens_details")
        if isinstance(prompt_details, dict) and "cached_tokens" in prompt_details:
            return True
        if "cache_read_input_tokens" in usage:
            return True
    return False


def tool_names(objects):
    """Return provider-reported native tool names, deduplicated by call ID."""
    named = {}
    unnamed = set()

    def remember(key, name):
        if name:
            named[key] = str(name)
            unnamed.discard(key)
        elif key not in named:
            unnamed.add(key)

    for object_index, obj in enumerate(objects):
        block = obj.get("content_block")
        if isinstance(block, dict) and block.get("type") in ("tool_use", "tool_call"):
            key = block.get("id") or block.get("index") or f"content:{object_index}"
            remember(str(key), block.get("name"))

        message = obj.get("message") if isinstance(obj.get("message"), dict) else {}
        for field, container in (("content", obj), ("message_content", message)):
            content = container.get("content", [])
            if not isinstance(content, list):
                continue
            for block_index, item in enumerate(content):
                if not isinstance(item, dict) or item.get("type") not in ("tool_use", "tool_call"):
                    continue
                key = item.get("id") or f"{field}:{object_index}:{block_index}"
                remember(str(key), item.get("name"))

        for choice_index, choice in enumerate(obj.get("choices", [])):
            part = choice.get("delta") or choice.get("message") or {}
            for call_index, call in enumerate(part.get("tool_calls", [])):
                function = call.get("function") or {}
                key = call.get("id") or call.get("index") or f"openai:{object_index}:{choice_index}:{call_index}"
                remember(str(key), function.get("name"))
    return Counter(named.values()), len(unnamed)


def new_role_accumulator():
    return {
        "calls": 0,
        "responses": 0,
        "usage_reported_calls": 0,
        "sums": {metric: 0 for metric in ROLE_METRICS},
        "reported": {metric: 0 for metric in ROLE_METRICS},
        "seconds": [],
    }


def new_turn_accumulator():
    return {role: new_role_accumulator() for role in ("agent", "tracker", "recap")}


def usable_seconds(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    value = float(value)
    return value if math.isfinite(value) and value >= 0 else None


def apply_response(acc, objects, seconds):
    stats = response_stats(objects)
    if not cache_read_reported(objects):
        stats["cached_tokens"] = None
    acc["responses"] += 1
    if stats["input_tokens"] is not None or stats["output_tokens"] is not None:
        acc["usage_reported_calls"] += 1
    for metric in ROLE_METRICS:
        value = stats.get(metric)
        if value is not None:
            acc["sums"][metric] += value
            acc["reported"][metric] += 1
    duration = usable_seconds(seconds)
    if duration is not None:
        acc["seconds"].append(duration)


def metric_value(acc, metric):
    return acc["sums"][metric] if acc["reported"][metric] else None


def duration_value(acc, calls, *, events_available):
    if not events_available:
        return None
    if calls == 0:
        return 0.0
    if not acc["seconds"]:
        return None
    return round(sum(acc["seconds"]), 3)


def classify_path(path):
    normalized = str(PurePosixPath(path)).replace("\\", "/").lower()
    parts = PurePosixPath(normalized).parts
    name = PurePosixPath(normalized).name
    if "tests" in parts or name.startswith("test_") or name.endswith("_test.py"):
        return "tests"
    if parts and parts[0] in {"data", "input", "inputs"}:
        return "data_input"
    if PurePosixPath(normalized).suffix in {".md", ".rst", ".txt"}:
        return "docs"
    if PurePosixPath(normalized).suffix == ".py":
        return "implementation_py"
    return "other_artifacts"


def header_path(line, marker):
    value = line[len(marker):].split("\t", 1)[0].strip()
    if value == "/dev/null":
        return None
    if value.startswith(("a/", "b/")):
        value = value[2:]
    return value


def file_header_at(lines, index):
    return (index + 1 < len(lines)
            and lines[index].startswith("--- ")
            and lines[index + 1].startswith("+++ "))


def parse_patch(path: Path):
    """Count unified-diff text lines; this is not a code-quality measure."""
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    files = {}
    index = 0
    while index < len(lines):
        if not file_header_at(lines, index):
            index += 1
            continue
        old_path = header_path(lines[index], "--- ")
        new_path = header_path(lines[index + 1], "+++ ")
        file_path = new_path or old_path
        index += 2
        added = deleted = 0
        in_hunk = False
        while index < len(lines) and not file_header_at(lines, index):
            line = lines[index]
            if line.startswith("@@"):
                in_hunk = True
            elif line.startswith("diff --git "):
                in_hunk = False
            elif in_hunk and line.startswith("+"):
                added += 1
            elif in_hunk and line.startswith("-"):
                deleted += 1
            index += 1
        if file_path is not None:
            stats = files.setdefault(file_path, {"added_lines": 0, "deleted_lines": 0})
            stats["added_lines"] += added
            stats["deleted_lines"] += deleted

    by_category = {category: {"files": 0, "added_lines": 0, "deleted_lines": 0}
                   for category in CATEGORIES}
    for file_path, stats in files.items():
        category = classify_path(file_path)
        by_category[category]["files"] += 1
        by_category[category]["added_lines"] += stats["added_lines"]
        by_category[category]["deleted_lines"] += stats["deleted_lines"]
    return {
        "available": True,
        "modified_files": len(files),
        "added_lines": sum(item["added_lines"] for item in files.values()),
        "deleted_lines": sum(item["deleted_lines"] for item in files.values()),
        "by_category": by_category,
        "files": [{"path": name, **stats} for name, stats in sorted(files.items())],
        "interpretation": "Patch line counts describe textual change volume, not code quality.",
    }


def read_events(events_path: Path):
    turns = defaultdict(new_turn_accumulator)
    tool_counts = Counter()
    unnamed_tool_uses = 0
    event_parse_errors = []
    unassigned_events = 0
    if not events_path.is_file():
        return None, tool_counts, unnamed_tool_uses, event_parse_errors, unassigned_events

    for line_number, line in enumerate(events_path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            event = json.loads(line)
        except json.JSONDecodeError as error:
            event_parse_errors.append({"line": line_number, "error": str(error)})
            continue
        kind = event.get("kind")
        turn = turn_number(event.get("turn"))
        if turn is None:
            if kind in {"user", "agent_request", "agent_response", "tracker_call", "recap_call"}:
                unassigned_events += 1
            continue
        accum = turns[turn]
        if kind == "agent_request":
            accum["agent"]["calls"] += 1
        elif kind == "agent_response":
            objects = event_objects(event)
            apply_response(accum["agent"], objects, event.get("seconds"))
            names, unnamed = tool_names(objects)
            tool_counts.update(names)
            unnamed_tool_uses += unnamed
        elif kind in {"tracker_call", "recap_call"}:
            role = kind.split("_", 1)[0]
            accum[role]["calls"] += 1
            objects = event_objects(event)
            apply_response(accum[role], objects, event.get("seconds"))
    return turns, tool_counts, unnamed_tool_uses, event_parse_errors, unassigned_events


def role_fields(row, role, acc, *, events_available):
    if not events_available:
        row[f"{role}_calls"] = None
        if role == "agent":
            row["agent_responses"] = None
        row[f"{role}_usage_reported_calls"] = None
        for metric in ROLE_METRICS:
            row[f"{role}_{metric}"] = None
            row[f"{role}_{metric}_reported_calls"] = None
        return

    row[f"{role}_calls"] = acc["calls"]
    if role == "agent":
        row["agent_responses"] = acc["responses"]
    row[f"{role}_usage_reported_calls"] = acc["usage_reported_calls"]
    for metric in ROLE_METRICS:
        row[f"{role}_{metric}"] = metric_value(acc, metric)
        row[f"{role}_{metric}_reported_calls"] = acc["reported"][metric]


def analyze_run(manifest_path: Path):
    run_id = manifest_path.parent.name
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    metadata = {key: manifest.get(key) for key in
                ("case_id", "harness", "method", "condition", "status")}
    skipped = None
    if manifest.get("status") != "completed":
        skipped = {"run_id": run_id, "status": manifest.get("status"),
                   "reason": "run status is not completed"}
        return [], skipped, [], Counter(), {}

    event_turns, run_tool_counts, unnamed, event_problems, unassigned = read_events(
        manifest_path.parent / "events.jsonl")
    events_file_available = (manifest_path.parent / "events.jsonl").is_file()
    events_available = event_turns is not None
    warnings = []
    if not events_available:
        warnings.append({"run_id": run_id, "issue": "events.jsonl missing"})
    if isinstance(event_problems, list) and event_problems:
        for problem in event_problems:
            warnings.append({"run_id": run_id, "issue": "malformed event line", **problem})
    if unassigned:
        warnings.append({"run_id": run_id, "issue": "events without a turn index",
                         "count": unassigned})

    manifest_turns = manifest.get("turns") or []
    manifest_by_turn = {}
    malformed_turns = 0
    for item in manifest_turns:
        turn = turn_number(item.get("index")) if isinstance(item, dict) else None
        if turn is None:
            malformed_turns += 1
        else:
            manifest_by_turn[turn] = item
    if malformed_turns:
        warnings.append({"run_id": run_id, "issue": "manifest turn missing a valid index",
                         "count": malformed_turns})

    turn_ids = set(manifest_by_turn)
    if events_available:
        turn_ids.update(event_turns)
        for turn in sorted(set(manifest_by_turn) - set(event_turns)):
            warnings.append({"run_id": run_id, "turn": turn,
                             "issue": "no events indexed for manifest turn"})
    rows = []
    for turn in sorted(turn_ids):
        accum = event_turns.get(turn, new_turn_accumulator()) if events_available else new_turn_accumulator()
        turn_events_available = events_available and turn in event_turns
        manifest_turn = manifest_by_turn.get(turn, {})
        manifest_seconds = usable_seconds(manifest_turn.get("seconds")) if isinstance(manifest_turn, dict) else None
        patch_path = manifest_path.parent / f"turn{turn:02d}.patch"
        try:
            patch = parse_patch(patch_path)
        except (OSError, UnicodeError) as error:
            patch = None
            warnings.append({"run_id": run_id, "turn": turn, "issue": "patch unreadable",
                             "detail": str(error)})
        if patch is None:
            warnings.append({"run_id": run_id, "turn": turn, "issue": "turn patch missing"})

        row = {
            "run_id": run_id,
            "case_id": metadata["case_id"],
            "harness": metadata["harness"],
            "method": metadata["method"],
            "condition": metadata["condition"],
            "turn": turn,
            "status": manifest.get("status"),
            "events_file_available": events_file_available,
            "events_available": turn_events_available,
            "events_source": f"results/{run_id}/events.jsonl",
            "manifest_turn_seconds": round(manifest_seconds, 3) if manifest_seconds is not None else None,
            "patch_source": f"results/{run_id}/turn{turn:02d}.patch",
            "patch": patch,
        }
        for role in ("agent", "tracker", "recap"):
            role_acc = accum[role]
            role_fields(row, role, role_acc, events_available=turn_events_available)
        row["agent_response_seconds"] = duration_value(
            accum["agent"], accum["agent"]["responses"], events_available=turn_events_available)
        row["tracker_seconds"] = duration_value(
            accum["tracker"], accum["tracker"]["calls"], events_available=turn_events_available)
        row["recap_seconds"] = duration_value(
            accum["recap"], accum["recap"]["calls"], events_available=turn_events_available)
        rows.append(row)
    if not turn_ids:
        warnings.append({"run_id": run_id, "issue": "no indexed turns in manifest or events"})
    histogram_info = {"unnamed_tool_uses": unnamed}
    return rows, skipped, warnings, run_tool_counts, histogram_info


def flatten_turn(row):
    patch = row.get("patch")
    flat = {key: value for key, value in row.items() if key != "patch"}
    flat.update({
        "patch_available": patch.get("available") if patch else None,
        "patch_modified_files": patch.get("modified_files") if patch else None,
        "patch_added_lines": patch.get("added_lines") if patch else None,
        "patch_deleted_lines": patch.get("deleted_lines") if patch else None,
    })
    for category in CATEGORIES:
        stats = patch["by_category"][category] if patch else None
        flat[f"patch_{category}_files"] = stats["files"] if stats else None
        flat[f"patch_{category}_added_lines"] = stats["added_lines"] if stats else None
        flat[f"patch_{category}_deleted_lines"] = stats["deleted_lines"] if stats else None
    return flat


def build_outputs(results_dir: Path):
    manifests = sorted(results_dir.glob("*/manifest.json"))
    rows = []
    skipped_runs = []
    warnings = []
    tool_counts = Counter()
    tools_by_harness = defaultdict(Counter)
    tools_by_method = defaultdict(Counter)
    unnamed_uses = 0
    completed_runs = 0
    for manifest_path in manifests:
        result = analyze_run(manifest_path)
        turn_rows, skipped, run_warnings, run_tools, tool_info = result
        if skipped:
            skipped_runs.append(skipped)
            continue
        completed_runs += 1
        rows.extend(turn_rows)
        warnings.extend(run_warnings)
        tool_counts.update(run_tools)
        unnamed_uses += tool_info.get("unnamed_tool_uses", 0)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        tools_by_harness[manifest.get("harness")].update(run_tools)
        tools_by_method[manifest.get("method")].update(run_tools)

    partial = (len(manifests) != EXPECTED_RUNS or skipped_runs or warnings)
    status = "partial" if partial else "complete"
    if len(manifests) != EXPECTED_RUNS:
        warnings.append({"issue": "manifest count differs from expected matrix",
                         "expected": EXPECTED_RUNS, "found": len(manifests)})
    scope = {
        "status": status,
        "expected_runs": EXPECTED_RUNS,
        "manifests_found": len(manifests),
        "completed_runs_included": completed_runs,
        "missing_run_manifests": max(0, EXPECTED_RUNS - len(manifests)),
        "noncompleted_runs_skipped": len(skipped_runs),
        "turn_rows": len(rows),
    }
    document = {
        "status": status,
        "scope": scope,
        "sources": {"results_directory": str(results_dir)},
        "timing_semantics": (
            "agent_response_seconds sums agent_response event durations; tracker_seconds and recap_seconds "
            "sum their own call-event durations. manifest_turn_seconds is the separate per-turn runtime "
            "recorded by the harness. These measurements are reported separately and are not assumed to "
            "be additive wall-clock components."
        ),
        "usage_semantics": (
            "Token totals sum only provider-reported fields. A metric is null when no response reports it; "
            "reported-call counts distinguish partial or absent usage from an observed zero. Cached tokens "
            "are the reported cache-read count and reasoning tokens remain a subset of completion tokens."
        ),
        "patch_semantics": (
            "Patch additions/deletions count textual unified-diff lines by changed-file category; they are "
            "descriptive edit volume, not code-quality scores."
        ),
        "tool_semantics": (
            "Tool histogram counts provider-reported native tool names by unique call ID in agent responses. "
            "It does not infer read/write operations from shell commands."
        ),
        "skipped_runs": skipped_runs,
        "warnings": warnings,
        "turns": rows,
    }
    histogram = {
        "status": status,
        "scope": scope,
        "counting_rule": document["tool_semantics"],
        "tool_name_counts": dict(sorted(tool_counts.items())),
        "counts_by_harness": {key: dict(sorted(value.items()))
                              for key, value in sorted(tools_by_harness.items(), key=lambda item: str(item[0]))},
        "counts_by_method": {key: dict(sorted(value.items()))
                             for key, value in sorted(tools_by_method.items(), key=lambda item: str(item[0]))},
        "unnamed_tool_uses": unnamed_uses,
        "skipped_runs": skipped_runs,
        "warnings": warnings,
    }
    return document, histogram


def csv_columns():
    columns = [
        "run_id", "case_id", "harness", "method", "condition", "turn", "status",
        "events_file_available", "events_available", "events_source", "manifest_turn_seconds", "agent_response_seconds",
        "tracker_seconds", "recap_seconds",
    ]
    for role in ("agent", "tracker", "recap"):
        if role == "agent":
            columns.extend(("agent_calls", "agent_responses"))
        else:
            columns.append(f"{role}_calls")
        columns.append(f"{role}_usage_reported_calls")
        for metric in ROLE_METRICS:
            columns.extend((f"{role}_{metric}", f"{role}_{metric}_reported_calls"))
    columns.extend(("patch_source", "patch_available", "patch_modified_files",
                    "patch_added_lines", "patch_deleted_lines"))
    for category in CATEGORIES:
        columns.extend((f"patch_{category}_files", f"patch_{category}_added_lines",
                        f"patch_{category}_deleted_lines"))
    return columns


def write_outputs(document, histogram, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "turns.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    flattened = [flatten_turn(row) for row in document["turns"]]
    with (output_dir / "turns.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=csv_columns(), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(flattened)
    (output_dir / "tool_histogram.json").write_text(
        json.dumps(histogram, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=PROJECT / "results")
    parser.add_argument("--output-dir", type=Path, default=PROJECT / "analysis")
    args = parser.parse_args(argv)
    try:
        document, histogram = build_outputs(args.results)
        write_outputs(document, histogram, args.output_dir)
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as error:
        print(f"analyze_turns: {error}", file=sys.stderr)
        return 2
    print(json.dumps({
        "status": document["status"],
        "runs_found": document["scope"]["manifests_found"],
        "completed_runs": document["scope"]["completed_runs_included"],
        "skipped_runs": document["scope"]["noncompleted_runs_skipped"],
        "turn_rows": document["scope"]["turn_rows"],
        "warnings": len(document["warnings"]),
        "output_dir": str(args.output_dir),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
