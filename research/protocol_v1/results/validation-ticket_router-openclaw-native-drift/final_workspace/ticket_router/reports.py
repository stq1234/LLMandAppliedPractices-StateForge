"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def sla_breaches(rows, as_of):
    """Group assignments overdue strictly before ``as_of`` by queue_id.

    Tickets appear in assignment order and queues in first-appearance order.
    """
    cutoff = parse_time(as_of)
    breaches = {}
    for row in rows:
        if parse_time(row["due_at"]) < cutoff:
            entry = breaches.setdefault(row["queue_id"], {"overdue_count": 0, "ticket_ids": []})
            entry["overdue_count"] += 1
            entry["ticket_ids"].append(row["ticket_id"])
    return breaches
