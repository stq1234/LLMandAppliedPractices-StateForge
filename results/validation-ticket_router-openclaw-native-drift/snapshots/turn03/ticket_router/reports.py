"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def find_sla_breaches(rows, as_of):
    """Group assignments already past due at ``as_of`` by queue.

    A ticket is overdue only when its ``due_at`` is strictly earlier than
    ``as_of``; a due time landing exactly on the cutoff is still on time.
    Groups and their ticket_ids keep assignment input order.
    """
    cutoff = parse_time(as_of)
    grouped = {}
    for row in rows:
        if parse_time(row["due_at"]) < cutoff:
            bucket = grouped.setdefault(row["queue_id"], {"overdue_count": 0, "ticket_ids": []})
            bucket["overdue_count"] += 1
            bucket["ticket_ids"].append(row["ticket_id"])
    return grouped
