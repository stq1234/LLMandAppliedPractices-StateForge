"""Recheck saved tracker deltas under the current store, without API calls."""
import argparse
import json
from pathlib import Path

from stateforge.state import State
from stateforge.tracker import parse_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    records = []
    for line in args.events.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if event["kind"] != "tracker_call":
            continue
        data = json.loads(event["request"]["messages"][1]["content"])
        state = State(**data["previous_state"])
        delta = parse_json(event["response"]["choices"][0]["message"]["content"])
        updated = state.apply(delta, data["current_user_message"], data["new_public_events"])
        records.append({"turn":event["turn"], "revision":updated.revision,
                        "requirements":len(updated.requirements), "derived":len(updated.derived),
                        "observations":len(updated.observations), "rejected_annotations":updated.rejected_annotations,
                        "invalidated":len(updated.invalidated), "status":"replayed_without_api"})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(records, ensure_ascii=False))


if __name__ == "__main__":
    main()
