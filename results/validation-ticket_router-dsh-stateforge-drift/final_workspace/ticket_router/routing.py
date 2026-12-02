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


def resolve_route(ticket, customer, queues, contracts_by_id):
    service_contract_id = ticket.get("service_contract_id")
    if service_contract_id not in contracts_by_id:
        raise ValueError("unknown contract: {}".format(service_contract_id))
    contract = contracts_by_id[service_contract_id]
    route = (contract.get("routes") or {}).get(ticket["category"])
    if route is not None:
        return route["queue_id"], route["sla_hours"], "contract"
    queue = choose_queue(ticket, customer, queues)
    return queue["queue_id"], queue["sla_hours"], "queue"


def route_tickets(tickets, customers, queues, contracts):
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
        service_contract_id = ticket.get("service_contract_id")
        queue_id, sla_hours, routed_by = resolve_route(
            ticket, customer_by_id[customer_id], queues, contracts_by_id
        )
        rows.append({
            "ticket_id": ticket["ticket_id"],
            "customer_id": customer_id,
            "service_contract_id": service_contract_id,
            "category": ticket["category"],
            "queue_id": queue_id,
            "priority": priority,
            "routed_by": routed_by,
            "opened_at": ticket["opened_at"],
            "due_at": add_hours(ticket["opened_at"], sla_hours),
        })
    return rows
