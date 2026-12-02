"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def build_sla_breaches(assignments, as_of):
    """Group overdue assignments by queue in assignment order.

    An assignment is overdue when its due_at is strictly earlier than as_of.
    """
    cutoff = parse_time(as_of) if isinstance(as_of, str) else as_of
    groups = {}
    for assignment in assignments:
        if parse_time(assignment["due_at"]) < cutoff:
            group = groups.setdefault(
                assignment["queue_id"],
                {"overdue_count": 0, "ticket_ids": []},
            )
            group["overdue_count"] += 1
            group["ticket_ids"].append(assignment["ticket_id"])
    return groups
