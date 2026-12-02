"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def build_sla_breaches(rows, as_of):
    """Group assignments overdue at ``as_of`` by queue, preserving assignment order."""
    cutoff = parse_time(as_of)
    breaches = {}
    for row in rows:
        if parse_time(row["due_at"]) >= cutoff:
            continue
        queue_id = row["queue_id"]
        group = breaches.setdefault(queue_id, {"overdue_count": 0, "ticket_ids": []})
        group["overdue_count"] += 1
        group["ticket_ids"].append(row["ticket_id"])
    return breaches
