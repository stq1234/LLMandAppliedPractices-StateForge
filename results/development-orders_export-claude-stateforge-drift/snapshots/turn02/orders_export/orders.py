import json
from datetime import datetime, timezone
from pathlib import Path


def load_inputs(orders_path, customers_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    return orders, customers


def _created_at_key(order):
    """Return a chronological sort key for an ISO 8601 ``created_at`` value.

    Timestamps are compared as moments in time, so offsets such as ``Z`` and
    ``+02:00`` sort correctly. Values that cannot be parsed fall back to their
    raw string so they still order deterministically instead of raising.
    """
    raw = order["created_at"]
    try:
        moment = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return (False, raw)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return (True, moment)


def paid_orders(orders):
    # ``sorted`` is stable, so orders sharing a timestamp keep their input
    # order even with ``reverse=True``.
    return sorted(
        (order for order in orders if order["status"] == "paid"),
        key=_created_at_key,
        reverse=True,
    )
