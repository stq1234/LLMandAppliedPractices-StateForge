"""Ticket report helpers."""

from .clock import parse_time


def group_sla_breaches(assignments, as_of):
    """Group overdue assignments by queue, preserving assignment order."""
    cutoff = parse_time(as_of)
    grouped = {}
    for assignment in assignments:
        if parse_time(assignment["due_at"]) >= cutoff:
            continue
        queue_id = assignment["queue_id"]
        group = grouped.setdefault(queue_id, {"overdue_count": 0, "ticket_ids": []})
        group["overdue_count"] += 1
        group["ticket_ids"].append(assignment["ticket_id"])
    return grouped


def row_count(rows):
    return len(rows)
