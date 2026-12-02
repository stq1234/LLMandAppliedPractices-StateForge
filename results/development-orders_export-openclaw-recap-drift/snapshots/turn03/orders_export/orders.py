"""Loading and ordering orders for the export."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path


EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
ONE_MICROSECOND = timedelta(microseconds=1)


def load_inputs(orders_path, customers_path):
    """Read the orders list and the customer profile mapping from JSON files."""
    with Path(orders_path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    with Path(customers_path).open(encoding="utf-8") as stream:
        customers = json.load(stream)
    return orders, normalize_customers(customers)


def normalize_customers(customers):
    """Accept either a {customer_id: profile} mapping or a list of profiles.

    The export no longer reads discount rates from customer profiles, but the
    file is still loaded so existing invocations keep working and profiles stay
    available for future reports.
    """
    if isinstance(customers, dict):
        return customers
    if isinstance(customers, list):
        return {customer["customer_id"]: customer for customer in customers}
    raise ValueError("customers.json must be an object or a list of profiles")


def parse_created_at(value):
    """Parse an ISO-8601 timestamp into an aware UTC datetime.

    Naive timestamps are treated as UTC. Unparseable values return ``None`` and
    sort after every parseable timestamp, so one bad row cannot break the run.
    """
    text = str(value).strip()
    if not text:
        return None
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _sort_key(index, order):
    """Oldest first, input order on ties, undated orders last.

    Timestamps become integer microseconds since the epoch so comparison stays
    exact (no float rounding). ``index`` is the original position, which keeps
    equal timestamps in input order and pushes undated rows to the end.
    """
    parsed = parse_created_at(order.get("created_at"))
    if parsed is None:
        return (1, 0, index)
    micros = (parsed - EPOCH) // ONE_MICROSECOND
    return (0, micros, index)


def exportable_orders(orders):
    """Return every order, oldest first, stable for equal timestamps."""
    selected = list(enumerate(orders))
    selected.sort(key=lambda item: _sort_key(item[0], item[1]))
    return [order for _, order in selected]
