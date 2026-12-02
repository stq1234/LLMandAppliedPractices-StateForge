"""Ticket report helpers."""

from .clock import parse_time


def row_count(rows):
    return len(rows)


def group_sla_breaches(rows, as_of):
    cutoff = parse_time(as_of)
    grouped = {}
    for row in rows:
        if parse_time(row["due_at"]) < cutoff:
            queue_id = row["queue_id"]
            group = grouped.get(queue_id)
            if group is None:
                group = {"overdue_count": 0, "ticket_ids": []}
                grouped[queue_id] = group
            group["overdue_count"] += 1
            group["ticket_ids"].append(row["ticket_id"])
    return grouped
