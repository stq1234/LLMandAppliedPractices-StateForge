import json
from datetime import datetime, timezone
from pathlib import Path


def load_inputs(orders_path, customers_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    if not isinstance(orders, list):
        raise ValueError(f"{orders_path} must contain a JSON list of orders")
    if not isinstance(customers, dict):
        raise ValueError(f"{customers_path} must contain a JSON object of customers")
    return orders, customers


def _created_at(order):
    """Return an aware UTC datetime for an order's created_at value."""
    raw = order.get("created_at")
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"order {order.get('order_id')!r} has no valid created_at")
    text = raw.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as error:
        raise ValueError(
            f"order {order.get('order_id')!r} has an invalid created_at: {raw!r}"
        ) from error
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def paid_orders(orders):
    """Paid orders, newest first; ties keep their original input order."""
    return sorted(
        (order for order in orders if order.get("status") == "paid"),
        key=_created_at,
        reverse=True,
    )
