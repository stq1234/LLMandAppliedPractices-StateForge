import json
from pathlib import Path


def load_events(path):
    events = []
    seen = set()
    with Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            event = json.loads(line)
            if event["event_id"] in seen:
                continue
            seen.add(event["event_id"])
            events.append(event)
    return events


def signed_cents(event):
    kind = event["kind"]
    if kind in ("credit", "refund"):
        return event["amount_cents"]
    if kind == "debit":
        return -event["amount_cents"]
    raise ValueError("unsupported event kind: " + event["kind"])
