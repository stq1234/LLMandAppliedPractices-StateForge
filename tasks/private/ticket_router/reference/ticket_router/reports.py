from .clock import format_time, parse_time


def sla_breaches(rows, as_of):
    cutoff = parse_time(as_of)
    grouped = {}
    for row in rows:
        if parse_time(row["due_at"]) < cutoff:
            entry = grouped.setdefault(row["queue_id"], {"overdue_count": 0, "ticket_ids": []})
            entry["overdue_count"] += 1
            entry["ticket_ids"].append(row["ticket_id"])
    return {key: grouped[key] for key in sorted(grouped)}
