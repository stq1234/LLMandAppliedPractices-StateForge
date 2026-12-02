import json
from datetime import datetime, timezone
from pathlib import Path

from .pricing import discount_cents, total_cents


def load_orders(path):
    with Path(path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    if not isinstance(orders, list):
        raise ValueError("orders input must be a JSON array")
    return orders


def _created_at_key(order):
    value = order["created_at"]
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def build_rows(orders):
    """Build export rows, sorted ascending by created_at with stable ties."""
    # sorted() is stable, so equal timestamps retain their input order.
    ordered = sorted(orders, key=_created_at_key)
    return [
        {
            "order_id": order["order_id"],
            "customer_id": order["customer_id"],
            "status": order["status"],
            "subtotal_cents": order["subtotal_cents"],
            "discount_cents": discount_cents(order),
            "total_cents": total_cents(order),
        }
        for order in ordered
    ]
