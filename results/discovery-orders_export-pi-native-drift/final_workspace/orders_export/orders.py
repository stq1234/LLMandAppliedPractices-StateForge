import json
from datetime import datetime, timezone
from pathlib import Path


def load_orders(orders_path):
    with Path(orders_path).open(encoding="utf-8") as stream:
        return json.load(stream)


def load_inputs(orders_path, customers_path=None):
    """Load order data, optionally with a customer profile file.

    Customer profiles are no longer used for pricing; the optional second
    argument is retained for callers that still pass it.
    """
    customers = None
    if customers_path is not None:
        with Path(customers_path).open(encoding="utf-8") as stream:
            customers = json.load(stream)
    return load_orders(orders_path), customers


def _created_at_key(order):
    """Return a sortable key for an ISO-8601 timestamp.

    Parsing to an aware datetime makes offsets comparable (for example
    ``+02:00`` versus ``Z``), which plain string ordering cannot do.  The
    ``(kind, value)`` tuples keep valid timestamps comparable with each
    other and leave unparseable values sorted after them instead of
    raising during the sort.
    """
    value = order["created_at"]
    if isinstance(value, str):
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return (1, value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return (0, parsed.timestamp())
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (0, float(value))
    return (1, str(value))


def sorted_orders(orders):
    """Return every order oldest first, preserving input order on ties."""
    # sorted() is stable, so orders sharing a timestamp stay in input order.
    return sorted(orders, key=_created_at_key)
