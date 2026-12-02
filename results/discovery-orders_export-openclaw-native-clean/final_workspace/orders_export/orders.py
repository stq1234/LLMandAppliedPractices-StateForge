"""Loading, row building, and ordering for the order export."""

import json
from datetime import datetime, timezone
from pathlib import Path

from .pricing import discount_cents, total_cents


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def load_orders(path):
    with Path(path).open(encoding="utf-8") as stream:
        orders = json.load(stream)
    if not isinstance(orders, list):
        raise ValueError("orders input must be a JSON array")
    return orders


def _created_at_key(order):
    """Sort key for created_at, tolerant of a trailing Z."""
    raw = order["created_at"]
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return (0, str(raw))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return (1, parsed)


def build_rows(orders):
    """One normalized row per order, oldest first, input order kept on ties."""
    ordered = sorted(orders, key=_created_at_key)  # sorted() is stable
    rows = []
    for order in ordered:
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": order["subtotal_cents"],
                "discount_cents": discount_cents(order),
                "total_cents": total_cents(order),
            }
        )
    return rows


def customer_totals(rows):
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return totals


def status_counts(rows):
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return counts
