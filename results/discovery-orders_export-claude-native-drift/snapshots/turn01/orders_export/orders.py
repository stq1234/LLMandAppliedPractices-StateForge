import json
from datetime import datetime, timezone
from pathlib import Path


def load_inputs(orders_path, customers_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    return orders, customers


def _instant(value):
    """Return a comparable UTC timestamp for an ISO-8601 created_at value."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def paid_orders(orders):
    # sorted() is stable, so equal instants keep their original input order.
    return sorted(
        (order for order in orders if order["status"] == "paid"),
        key=lambda order: _instant(order["created_at"]),
        reverse=True,
    )
