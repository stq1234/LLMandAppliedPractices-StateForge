import json
from pathlib import Path

KINDS = ("credit", "debit", "refund")
REQUIRED_FIELDS = (
    "event_id",
    "account_id",
    "currency",
    "kind",
    "amount_cents",
    "occurred_at",
)


def load_events(path):
    """Return first-occurrence events, validated, in input order."""
    events = []
    seen = set()
    source = Path(path)
    try:
        stream = source.open(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read input {source}: {exc.strerror}") from exc
    with stream:
        for number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{source}:{number}: invalid JSON: {exc.msg}"
                ) from exc
            if not isinstance(event, dict):
                raise ValueError(f"{source}:{number}: event must be a JSON object")
            event_id = require_field(event, "event_id", source, number)
            if event_id in seen:
                continue
            validate_event(event, source, number)
            seen.add(event_id)
            events.append(event)
    return events


def require_field(event, name, source, number):
    try:
        return event[name]
    except KeyError:
        raise ValueError(
            f"{source}:{number}: missing required field '{name}'"
        ) from None


def validate_event(event, source, number):
    """Reject an event before it can reach any balance arithmetic."""
    for name in REQUIRED_FIELDS:
        require_field(event, name, source, number)
    amount = event["amount_cents"]
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise ValueError(
            f"{source}:{number}: amount_cents must be a positive integer"
        )
    if event["kind"] not in KINDS:
        raise ValueError(
            f"{source}:{number}: unsupported event kind: {event['kind']}"
        )


def signed_cents(event):
    amount = event["amount_cents"]
    if event["kind"] in ("credit", "refund"):
        return amount
    return -amount
