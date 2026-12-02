import json
from pathlib import Path


class LedgerError(ValueError):
    """Raised when an input event cannot be parsed or replayed."""


CREDIT_KINDS = ("credit", "refund")
SUPPORTED_KINDS = CREDIT_KINDS + ("debit",)


def load_events(path):
    events = []
    seen = set()
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            location = f"{path}:{line_number}"
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise LedgerError(f"{location}: invalid JSON: {exc.msg}") from exc
            if not isinstance(event, dict):
                raise LedgerError(f"{location}: event must be a JSON object")
            if "event_id" not in event:
                raise LedgerError(f"{location}: missing event_id")

            try:
                duplicate = event["event_id"] in seen
            except TypeError as exc:
                raise LedgerError(f"{location}: event_id must be hashable") from exc
            if duplicate:
                continue

            validate_event(event, location)
            seen.add(event["event_id"])
            events.append(event)
    return events


def validate_event(event, location="event"):
    for field in ("account_id", "currency", "kind", "amount_cents", "occurred_at"):
        if field not in event:
            raise LedgerError(f"{location}: missing {field}")

    if event["kind"] not in SUPPORTED_KINDS:
        raise LedgerError(f"{location}: unsupported event kind: {event['kind']!r}")

    amount = event["amount_cents"]
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise LedgerError(f"{location}: amount_cents must be a positive integer")

    if not isinstance(event["occurred_at"], str) or len(event["occurred_at"]) < 10:
        raise LedgerError(f"{location}: occurred_at must be an ISO date/time string")


def signed_cents(event):
    amount = event["amount_cents"]
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise LedgerError("amount_cents must be a positive integer")

    if event["kind"] in CREDIT_KINDS:
        return amount
    if event["kind"] == "debit":
        return -amount
    raise LedgerError("unsupported event kind: " + repr(event["kind"]))
