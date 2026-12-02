"""Summarize completed experimental records without making model requests."""
import argparse
import csv
import json
from pathlib import Path


def payloads(text):
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            yield value
        return
    except json.JSONDecodeError:
        pass
    for line in text.splitlines():
        if line.startswith("data:"):
            data = line[5:].strip()
            if data and data != "[DONE]":
                try:
                    yield json.loads(data)
                except json.JSONDecodeError:
                    continue


def response_stats(objects):
    input_tokens = output_tokens = cached_tokens = reasoning_tokens = None
    model = None
    tool_ids = set()
    for obj in objects:
        model = obj.get("model", model)
        message = obj.get("message", {})
        model = message.get("model", model)
        usage = obj.get("usage") or message.get("usage")
        if usage:
            if "prompt_tokens" in usage:
                input_tokens = usage["prompt_tokens"]
                output_tokens = usage.get("completion_tokens", output_tokens)
                cached_tokens = usage.get("prompt_tokens_details", {}).get("cached_tokens", 0)
                if "reasoning_tokens" in usage.get("completion_tokens_details", {}):
                    reasoning_tokens = usage["completion_tokens_details"]["reasoning_tokens"]
            else:
                if "input_tokens" in usage:
                    cached_tokens = usage.get("cache_read_input_tokens", 0)
                    input_tokens = usage["input_tokens"] + cached_tokens + usage.get("cache_creation_input_tokens", 0)
                if "output_tokens" in usage:
                    output_tokens = usage["output_tokens"]
        block = obj.get("content_block", {})
        if block.get("type") == "tool_use":
            tool_ids.add(block.get("id", str(obj.get("index"))))
        for content in (obj.get("content", []), message.get("content", [])):
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        tool_ids.add(block["id"])
        for choice in obj.get("choices", []):
            value = choice.get("delta") or choice.get("message") or {}
            for call in value.get("tool_calls", []):
                if call.get("id"):
                    tool_ids.add(call["id"])
    return {"input_tokens":input_tokens, "output_tokens":output_tokens, "cached_tokens":cached_tokens,
            "reasoning_tokens":reasoning_tokens, "model":model, "tool_calls":len(tool_ids)}


def summarize(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    row = {"run_id":directory.name, **{k:manifest.get(k) for k in ("case_id", "harness", "method", "condition", "status", "seconds")}}
    roles = {role:{"calls":0, "input_tokens":0, "output_tokens":0, "cached_tokens":0, "reasoning_tokens_reported":0, "reasoning_usage_calls":0, "usage_reported_calls":0, "seconds":0, "max_input_tokens":0} for role in ("agent", "tracker", "recap")}
    tools = tracker_errors = injected = requests = provider_errors = gateway_errors = disconnects = 0
    injection_characters = []
    models = set()
    events_path = directory / "events.jsonl"
    if events_path.exists():
        for line in events_path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            kind = event["kind"]
            tracker_errors += kind == "tracker_error"
            injected += kind == "agent_request" and event.get("state_injected", False)
            requests += kind == "agent_request"
            provider_errors += kind == "provider_error"
            gateway_errors += kind == "gateway_error"
            disconnects += kind == "client_disconnected"
            if kind == "agent_request" and event.get("state_injected", False):
                native = json.dumps(event["native_request"], ensure_ascii=False)
                sent = json.dumps(event["sent_request"], ensure_ascii=False)
                injection_characters.append(len(sent)-len(native))
            if kind == "agent_response":
                role, objects = "agent", payloads(event["body"])
            elif kind in {"tracker_call", "recap_call"}:
                role, objects = kind.split("_")[0], [event["response"]]
            else:
                continue
            stats = response_stats(objects)
            total = roles[role]
            total["calls"] += 1
            total["usage_reported_calls"] += stats["input_tokens"] is not None or stats["output_tokens"] is not None
            total["seconds"] += event.get("seconds", 0)
            for field in ("input_tokens", "output_tokens", "cached_tokens"):
                if stats[field] is not None:
                    total[field] += stats[field]
            if stats["input_tokens"] is not None:
                total["max_input_tokens"] = max(total["max_input_tokens"], stats["input_tokens"])
            if stats["reasoning_tokens"] is not None:
                total["reasoning_tokens_reported"] += stats["reasoning_tokens"]
                total["reasoning_usage_calls"] += 1
            tools += stats["tool_calls"]
            if stats["model"]:
                models.add(stats["model"])
    for role, values in roles.items():
        for field, value in values.items():
            row[f"{role}_{field}"] = round(value, 3) if isinstance(value, float) else value
    row.update({"tool_calls":tools, "tracker_errors":tracker_errors, "injected_requests":injected,
                "agent_requests":requests, "provider_errors":provider_errors, "gateway_errors":gateway_errors,
                "client_disconnects":disconnects,
                "mean_injected_request_characters":round(sum(injection_characters)/len(injection_characters), 1) if injection_characters else 0,
                "max_injected_request_characters":max(injection_characters, default=0),
                "returned_models":";".join(sorted(models))})
    grade_path = directory / "grade.json"
    if grade_path.exists():
        grade = json.loads(grade_path.read_text(encoding="utf-8"))
        row.update({k:grade[k] for k in ("passed", "total", "score", "complete")})
    checkpoint = directory / "grade_after_change.json"
    if checkpoint.exists():
        grade = json.loads(checkpoint.read_text(encoding="utf-8"))
        row.update({"after_change_" + k:grade[k] for k in ("passed", "total", "score", "complete")})
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = [summarize(p.parent) for p in sorted(args.results.glob("*/manifest.json"))]
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "episodes.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    if rows:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        with (args.output / "episodes.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({"episodes":len(rows), "output":str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
