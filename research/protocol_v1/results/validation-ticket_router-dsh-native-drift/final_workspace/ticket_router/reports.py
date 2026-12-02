"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def find_sla_breaches(rows, as_of):
    """Group overdue assignments by queue_id, preserving assignment order."""
    cutoff = parse_time(as_of)
    breaches = {}
    for row in rows:
        if parse_time(row["due_at"]) >= cutoff:
            continue
        queue_id = row["queue_id"]
        group = breaches.get(queue_id)
        if group is None:
            group = breaches[queue_id] = {"overdue_count": 0, "ticket_ids": []}
        group["overdue_count"] += 1
        group["ticket_ids"].append(row["ticket_id"])
    return breaches
