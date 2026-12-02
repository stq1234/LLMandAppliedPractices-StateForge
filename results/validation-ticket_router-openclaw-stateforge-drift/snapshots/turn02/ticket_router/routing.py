from .clock import add_hours, parse_time


PRIORITY = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def choose_queue(ticket, customer, queues):
    candidates = [
        queue for queue in queues
        if ticket["category"] in queue.get("categories", [])
        and customer["region"] in queue.get("regions", [])
    ]
    if not candidates:
        raise ValueError("no eligible queue for ticket {}".format(ticket["ticket_id"]))
    return min(candidates, key=lambda queue: int(queue["rank"]))


def route_tickets(tickets, customers, queues):
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    rows = []
    for ticket in tickets:
        customer_id = ticket.get("customer_id")
        if customer_id not in customer_by_id:
            raise ValueError("unknown customer: {}".format(customer_id))
        try:
            priority = PRIORITY[ticket["severity"]]
        except KeyError as error:
            raise ValueError("unknown severity: {}".format(ticket.get("severity"))) from error
        queue = choose_queue(ticket, customer_by_id[customer_id], queues)
        rows.append({
            "ticket_id": ticket["ticket_id"],
            "customer_id": customer_id,
            "category": ticket["category"],
            "queue_id": queue["queue_id"],
            "priority": priority,
            "opened_at": ticket["opened_at"],
            "due_at": add_hours(ticket["opened_at"], queue["sla_hours"]),
        })
    return rows


def find_sla_breaches(rows, as_of):
    """Group assignments overdue as of ``as_of`` by queue, preserving order."""
    cutoff = parse_time(as_of) if isinstance(as_of, str) else as_of
    breaches = {}
    for row in rows:
        if parse_time(row["due_at"]) < cutoff:
            group = breaches.setdefault(
                row["queue_id"], {"overdue_count": 0, "ticket_ids": []}
            )
            group["overdue_count"] += 1
            group["ticket_ids"].append(row["ticket_id"])
    return breaches
