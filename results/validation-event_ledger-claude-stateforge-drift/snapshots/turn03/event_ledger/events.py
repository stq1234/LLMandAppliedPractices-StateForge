import json
from datetime import date
from pathlib import Path

REQUIRED_FIELDS = (
    "event_id",
    "account_id",
    "currency",
    "kind",
    "amount_cents",
    "occurred_at",
)
STRING_FIELDS = ("event_id", "account_id", "currency", "kind", "occurred_at")
VALID_KINDS = ("credit", "debit", "refund")


def load_events(path):
    """Read JSON Lines, keeping the first event for each event_id."""
    events = []
    seen = set()
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"{path}:{line_number}: invalid JSON: {error.msg}"
                ) from error
            if not isinstance(event, dict):
                raise ValueError(f"{path}:{line_number}: expected a JSON object")

            event_id = event.get("event_id")
            if isinstance(event_id, str) and event_id in seen:
                continue

            validate_event(event, path, line_number)
            seen.add(event_id)
            events.append(event)
    return events


def validate_event(event, path="<event>", line_number=None):
    def fail(message):
        where = path if line_number is None else f"{path}:{line_number}"
        raise ValueError(f"{where}: {message}")

    missing = [field for field in REQUIRED_FIELDS if field not in event]
    if missing:
        fail("missing field(s): " + ", ".join(missing))

    for field in STRING_FIELDS:
        if not isinstance(event[field], str) or not event[field]:
            fail(f"{field} must be a non-empty string")

    if event["kind"] not in VALID_KINDS:
        fail(f"unsupported kind: {event['kind']!r}")

    amount = event["amount_cents"]
    if isinstance(amount, bool) or not isinstance(amount, int):
        fail("amount_cents must be an integer")
    if amount <= 0:
        fail("amount_cents must be positive")

    try:
        date.fromisoformat(event["occurred_at"][:10])
    except ValueError:
        fail("occurred_at must start with an ISO date (YYYY-MM-DD)")


def signed_cents(event):
    if event["kind"] in ("credit", "refund"):
        return event["amount_cents"]
    if event["kind"] == "debit":
        return -event["amount_cents"]
    raise ValueError("unsupported event kind: " + event["kind"])
