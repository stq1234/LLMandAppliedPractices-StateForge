"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def summarize_sla_breaches(assignments, as_of):
    """Group overdue assignments by queue_id.

    A ticket is overdue when its due_at is strictly earlier than ``as_of``.
    Groups keep the order queues first appear in the assignment list, and each
    group's ticket_ids keep assignment order.
    """
    cutoff = parse_time(as_of) if isinstance(as_of, str) else as_of
    groups = {}
    for row in assignments:
        if parse_time(row["due_at"]) < cutoff:
            group = groups.setdefault(row["queue_id"], [])
            group.append(row["ticket_id"])
    return {
        queue_id: {"overdue_count": len(ticket_ids), "ticket_ids": ticket_ids}
        for queue_id, ticket_ids in groups.items()
    }
