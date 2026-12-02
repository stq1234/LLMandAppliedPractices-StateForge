import json
from datetime import datetime, timezone
from pathlib import Path


def load_orders(orders_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        return json.load(stream)


def parse_created_at(value):
    """Parse an ISO-8601 timestamp into an aware UTC datetime."""
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def ordered_orders(orders):
    """All statuses, oldest first; stable sort keeps input order on ties."""
    return sorted(orders, key=lambda order: parse_created_at(order["created_at"]))
