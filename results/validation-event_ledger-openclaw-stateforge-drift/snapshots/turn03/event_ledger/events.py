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
    amount = event["amount_cents"]
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise ValueError("amount_cents must be a positive integer")
    if event["kind"] in ("credit", "refund"):
        return amount
    if event["kind"] == "debit":
        return -amount
    raise ValueError("unsupported event kind: " + event["kind"])
