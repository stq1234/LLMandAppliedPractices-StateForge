import json
from datetime import datetime, timezone
from pathlib import Path


def load_inputs(orders_path, customers_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    return orders, customers


def parse_created_at(value):
    """Parse an ISO-8601 timestamp into an aware UTC datetime."""
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def paid_orders(orders):
    # sorted() is stable, so equal timestamps keep their input order.
    return sorted(
        (order for order in orders if order["status"] == "paid"),
        key=lambda order: parse_created_at(order["created_at"]),
        reverse=True,
    )
