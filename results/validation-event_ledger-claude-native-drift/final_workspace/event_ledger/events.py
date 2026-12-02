"""Loading and validation of JSON Lines ledger events."""

import json
from datetime import datetime
from pathlib import Path

REQUIRED_TEXT_FIELDS = ("event_id", "account_id", "currency", "kind", "occurred_at")
SUPPORTED_KINDS = ("credit", "debit", "refund")


class EventError(ValueError):
    """Raised when an input line does not describe a valid ledger event."""


def _validate(event, line_number):
    if not isinstance(event, dict):
        raise EventError(f"line {line_number}: event must be a JSON object")

    for field in REQUIRED_TEXT_FIELDS:
        value = event.get(field)
        if not isinstance(value, str) or not value:
            raise EventError(
                f"line {line_number}: {field} must be a non-empty string"
            )

    if event["kind"] not in SUPPORTED_KINDS:
        raise EventError(
            f"line {line_number}: unsupported event kind {event['kind']!r}"
        )

    try:
        datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00"))
    except ValueError as exc:
        raise EventError(
            f"line {line_number}: occurred_at is not an ISO-8601 timestamp: "
            f"{event['occurred_at']!r}"
        ) from exc

    amount = event.get("amount_cents")
    # bool is a subclass of int, but true/false is not an amount.
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise EventError(
            f"line {line_number}: amount_cents must be a positive integer"
        )


def load_events(path):
    """Return events from *path*, keeping only the first occurrence of each ID."""
    events = []
    seen = set()
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise EventError(f"line {line_number}: invalid JSON: {exc.msg}") from exc
            _validate(event, line_number)
            if event["event_id"] in seen:
                continue
            seen.add(event["event_id"])
            events.append(event)
    return events


def signed_cents(event):
    """Return the balance delta in cents for a validated event."""
    if event["kind"] in ("credit", "refund"):
        return event["amount_cents"]
    if event["kind"] == "debit":
        return -event["amount_cents"]
    raise EventError(f"unsupported event kind: {event['kind']!r}")
