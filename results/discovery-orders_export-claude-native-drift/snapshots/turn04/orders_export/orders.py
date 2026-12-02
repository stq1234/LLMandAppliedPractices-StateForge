import json
from datetime import datetime, timezone
from pathlib import Path


def load_inputs(orders_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        return json.load(stream)


def _instant(value):
    """Return a comparable UTC timestamp for an ISO-8601 created_at value."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def export_orders(orders):
    """Every order, oldest first; equal instants keep their input order."""
    # sorted() is stable, so ties preserve the original sequence.
    return sorted(orders, key=lambda order: _instant(order["created_at"]))
