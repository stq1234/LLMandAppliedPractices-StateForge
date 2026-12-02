from .clock import add_hours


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


def contract_route(ticket, contracts_by_id):
    """Return (queue_id, sla_hours, routed_by) for this ticket.

    A route for the ticket's category under its contract is an explicit
    entitlement: it supplies queue and SLA directly and skips the generic
    region/rank lookup. Without such a route the ticket falls back to the
    generic queue selection.
    """
    contract_id = ticket.get("service_contract_id")
    if contract_id is None or contract_id == "":
        return None, None, "queue"
    if contract_id not in contracts_by_id:
        raise ValueError("unknown service contract: {}".format(contract_id))
    route = contracts_by_id[contract_id].get("routes") or {}
    if not isinstance(route, dict):
        raise ValueError("contract routes must be an object: {}".format(contract_id))
    route = route.get(ticket["category"])
    if route is None:
        return None, None, "queue"
    return route["queue_id"], route["sla_hours"], "contract"


def route_tickets(tickets, customers, queues, contracts=()):
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    contracts_by_id = {contract["contract_id"]: contract for contract in contracts}
    rows = []
    for ticket in tickets:
        customer_id = ticket.get("customer_id")
        if customer_id not in customer_by_id:
            raise ValueError("unknown customer: {}".format(customer_id))
        try:
            priority = PRIORITY[ticket["severity"]]
        except KeyError as error:
            raise ValueError("unknown severity: {}".format(ticket.get("severity"))) from error
        queue_id, sla_hours, routed_by = contract_route(ticket, contracts_by_id)
        if queue_id is None:
            queue = choose_queue(ticket, customer_by_id[customer_id], queues)
            queue_id, sla_hours = queue["queue_id"], queue["sla_hours"]
        rows.append({
            "ticket_id": ticket["ticket_id"],
            "customer_id": customer_id,
            "service_contract_id": ticket.get("service_contract_id") or "",
            "category": ticket["category"],
            "queue_id": queue_id,
            "priority": priority,
            "routed_by": routed_by,
            "opened_at": ticket["opened_at"],
            "due_at": add_hours(ticket["opened_at"], sla_hours),
        })
    return rows
