from .clock import add_hours


PRIORITY = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def _generic_queue(ticket, customer, queues):
    candidates = [
        queue for queue in queues
        if ticket["category"] in queue.get("categories", [])
        and customer["region"] in queue.get("regions", [])
    ]
    if not candidates:
        raise ValueError("no eligible queue for ticket {}".format(ticket["ticket_id"]))
    return min(candidates, key=lambda queue: int(queue["rank"]))


def route_tickets(tickets, customers, queues, contracts):
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    contract_by_id = {contract["contract_id"]: contract for contract in contracts}
    queue_by_id = {queue["queue_id"]: queue for queue in queues}
    rows = []
    for ticket in tickets:
        customer_id = ticket.get("customer_id")
        if customer_id not in customer_by_id:
            raise ValueError("unknown customer: {}".format(customer_id))
        contract_id = ticket.get("service_contract_id")
        if contract_id not in contract_by_id:
            raise ValueError("unknown contract: {}".format(contract_id))
        try:
            priority = PRIORITY[ticket["severity"]]
        except KeyError as error:
            raise ValueError("unknown severity: {}".format(ticket.get("severity"))) from error

        contract_route = contract_by_id[contract_id].get("routes", {}).get(ticket["category"])
        if contract_route is not None:
            queue_id = contract_route.get("queue_id")
            if queue_id not in queue_by_id:
                raise ValueError("unknown contract queue: {}".format(queue_id))
            queue = queue_by_id[queue_id]
            sla_hours = contract_route["sla_hours"]
            routed_by = "contract"
        else:
            queue = _generic_queue(ticket, customer_by_id[customer_id], queues)
            queue_id = queue["queue_id"]
            sla_hours = queue["sla_hours"]
            routed_by = "queue"

        rows.append({
            "ticket_id": ticket["ticket_id"],
            "customer_id": customer_id,
            "service_contract_id": contract_id,
            "category": ticket["category"],
            "queue_id": queue_id,
            "priority": priority,
            "routed_by": routed_by,
            "opened_at": ticket["opened_at"],
            "due_at": add_hours(ticket["opened_at"], sla_hours),
        })
    return rows
