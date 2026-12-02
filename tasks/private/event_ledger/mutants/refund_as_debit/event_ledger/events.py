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
    if event["kind"] == "credit":
        return event["amount_cents"]
    if event["kind"] in ("debit", "refund"):
        # Defect: a refund is treated as an outgoing debit.
        return -event["amount_cents"]
    raise ValueError("unsupported event kind: " + event["kind"])
