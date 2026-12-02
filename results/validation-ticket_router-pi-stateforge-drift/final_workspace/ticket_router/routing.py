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


def _contracts_by_id(contracts):
    if contracts is None:
        return None
    if isinstance(contracts, dict):
        contracts = contracts.get("contracts", list(contracts.values()))
    return {contract["contract_id"]: contract for contract in contracts}


def route_tickets(tickets, customers, queues, contracts=None):
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    contract_by_id = _contracts_by_id(contracts)
    rows = []
    for ticket in tickets:
        customer_id = ticket.get("customer_id")
        if customer_id not in customer_by_id:
            raise ValueError("unknown customer: {}".format(customer_id))
        customer = customer_by_id[customer_id]

        service_contract_id = ticket.get("service_contract_id")
        contract = None
        if contract_by_id is not None:
            if service_contract_id not in contract_by_id:
                raise ValueError("unknown contract: {}".format(service_contract_id))
            contract = contract_by_id[service_contract_id]

        route = None
        if contract is not None:
            route = contract.get("routes", {}).get(ticket["category"])

        if route is not None:
            queue_id = route["queue_id"]
            sla_hours = route["sla_hours"]
            routed_by = "contract"
        else:
            queue = choose_queue(ticket, customer, queues)
            queue_id = queue["queue_id"]
            sla_hours = queue["sla_hours"]
            routed_by = "queue"

        try:
            priority = PRIORITY[ticket["severity"]]
        except KeyError as error:
            raise ValueError("unknown severity: {}".format(ticket.get("severity"))) from error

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
