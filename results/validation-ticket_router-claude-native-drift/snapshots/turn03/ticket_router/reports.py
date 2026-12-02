"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def sla_breaches(rows, as_of):
    """Group assignments overdue at ``as_of`` by queue, in assignment order."""
    cutoff = parse_time(as_of)
    breaches = {}
    for row in rows:
        if parse_time(row["due_at"]) < cutoff:
            breached = breaches.setdefault(row["queue_id"], {"overdue_count": 0, "ticket_ids": []})
            breached["overdue_count"] += 1
            breached["ticket_ids"].append(row["ticket_id"])
    return breaches
