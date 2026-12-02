"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def sla_breaches(rows, as_of):
    cutoff = parse_time(as_of)
    groups = {}
    for row in rows:
        if parse_time(row["due_at"]) >= cutoff:
            continue
        group = groups.setdefault(row["queue_id"], [])
        group.append(row["ticket_id"])
    return {
        queue_id: {"overdue_count": len(ticket_ids), "ticket_ids": ticket_ids}
        for queue_id, ticket_ids in groups.items()
    }
