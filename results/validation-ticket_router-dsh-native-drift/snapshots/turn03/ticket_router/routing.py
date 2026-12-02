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
    try:
        return min(candidates, key=lambda queue: float(queue["rank"]))
    except (TypeError, ValueError) as error:
        raise ValueError("invalid queue rank for ticket {}".format(ticket["ticket_id"])) from error


def _resolve_contract(ticket, contracts_by_id):
    contract_id = ticket.get("service_contract_id")
    if contract_id in (None, ""):
        return None
    try:
        return contracts_by_id[contract_id]
    except KeyError as error:
        raise ValueError("unknown contract: {}".format(contract_id)) from error


def _contract_route(ticket, contract):
    routes = contract.get("routes") or {}
    if not isinstance(routes, dict):
        raise ValueError("invalid routes for contract {}".format(contract.get("contract_id")))
    if ticket["category"] not in routes:
        return None
    try:
        route = routes[ticket["category"]]
        return route["queue_id"], route["sla_hours"]
    except (KeyError, TypeError) as error:
        raise ValueError(
            "invalid contract route for ticket {} and category {}".format(
                ticket["ticket_id"], ticket["category"]
            )
        ) from error


def route_tickets(tickets, customers, queues, contracts=None):
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    contract_by_id = {contract["contract_id"]: contract for contract in (contracts or [])}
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
        contract = _resolve_contract(ticket, contract_by_id)
        contract_route = _contract_route(ticket, contract) if contract is not None else None
        if contract_route is not None:
            queue_id, sla_hours = contract_route
            routed_by = "contract"
        else:
            queue = choose_queue(ticket, customer_by_id[customer_id], queues)
            queue_id, sla_hours = queue["queue_id"], queue["sla_hours"]
            routed_by = "queue"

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
