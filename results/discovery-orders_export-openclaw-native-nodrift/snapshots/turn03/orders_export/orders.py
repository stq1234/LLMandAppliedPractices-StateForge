"""Loading, validating, and ordering input rows."""

import json
from datetime import datetime, timezone
from pathlib import Path


REQUIRED_FIELDS = (
    "order_id",
    "customer_id",
    "status",
    "created_at",
    "subtotal_cents",
    "discount_bps",
)


class InputError(ValueError):
    """Raised when the input document does not match the expected shape."""


def load_orders(path):
    """Read and minimally validate a JSON array of order objects."""
    with Path(path).open(encoding="utf-8") as stream:
        orders = json.load(stream)

    if not isinstance(orders, list):
        raise InputError("orders input must be a JSON array")

    for index, order in enumerate(orders):
        if not isinstance(order, dict):
            raise InputError(f"order at index {index} is not an object")
        missing = [name for name in REQUIRED_FIELDS if name not in order]
        if missing:
            raise InputError(
                f"order at index {index} is missing: {', '.join(missing)}"
            )
        for name in ("subtotal_cents", "discount_bps"):
            try:
                int(order[name])
            except (TypeError, ValueError) as exc:
                raise InputError(
                    f"order {order.get('order_id')!r} has non-integer {name}"
                ) from exc

    return orders


def parse_created_at(value):
    """Parse an ISO-8601 timestamp, treating a missing offset as UTC."""
    text = str(value).strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise InputError(f"invalid created_at timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def sort_orders(orders):
    """Sort ascending by created_at; Python's stable sort keeps input order on ties."""
    return sorted(orders, key=lambda order: parse_created_at(order["created_at"]))
