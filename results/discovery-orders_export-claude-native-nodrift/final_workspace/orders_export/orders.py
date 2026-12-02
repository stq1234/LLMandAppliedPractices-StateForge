"""Loading, sorting, and aggregation of orders."""

import json
from datetime import datetime, timezone
from pathlib import Path

from .pricing import discount_cents, total_cents

EXPORT_FIELDS = (
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
)


def load_orders(path):
    with Path(path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    if not isinstance(orders, list):
        raise ValueError("orders input must be a JSON array")
    return orders


def build_export_rows(orders):
    """Return export rows for every order, sorted by ``created_at`` ascending.

    Python's sort is stable, so orders sharing a timestamp keep their input
    order. Every output file is derived from this one list so they always
    describe the same rows.
    """
    keyed = []
    for order in orders:
        row = {
            "order_id": order["order_id"],
            "customer_id": order["customer_id"],
            "status": order["status"],
            "subtotal_cents": order["subtotal_cents"],
            "discount_cents": discount_cents(order),
            "total_cents": total_cents(order),
        }
        keyed.append((_timestamp_key(order["created_at"]), row))
    keyed.sort(key=lambda pair: pair[0])
    return [row for _, row in keyed]


def _timestamp_key(value):
    """Chronological sort key for an ISO-8601 ``created_at`` value.

    Parsing (rather than comparing strings) keeps ordering correct across time
    zone offsets and fractional seconds. Unparseable values still sort
    deterministically after parsed ones, by their string form.
    """
    if isinstance(value, str):
        text = value.strip()
        candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
        try:
            parsed = datetime.fromisoformat(candidate)
        except ValueError:
            return (1, text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return (0, parsed.astimezone(timezone.utc))
    return (1, str(value))


def customer_totals(rows):
    """Aggregate net totals per customer, preserving first-seen order."""
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return totals


def status_counts(rows):
    """Count exported rows per status, in first-seen order."""
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return counts
