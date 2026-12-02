from .clock import add_hours
from .contracts import contracts_by_id, resolve_contract_route


PRIORITY = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def choose_queue(ticket, customer, queues):
    candidates = [
        queue for queue in queues
        if ticket["category"] in queue.get("categories", [])
        and customer["region"] in queue.get("regions", [])
    ]
    if not candidates:
        raise ValueError("no eligible queue for ticket {}".format(ticket["ticket_id"]))
    # min() is stable: ties on rank keep the earliest queue in the rules file.
    return min(candidates, key=lambda queue: float(queue["rank"]))


def route_tickets(tickets, customers, queues, contracts=None):
    """Route tickets to queues or service-contract obligations.

    A known contract's category route is an explicit entitlement: it overrides
    rank selection, supplies its own sla_hours, and bypasses the region filter.
    A known contract without a route for the category falls back to the generic
    category-and-region queue selection.
    """
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    if contracts is None:
        contract_index = {}
    elif isinstance(contracts, dict):
        contract_index = contracts
    else:
        contract_index = contracts_by_id(contracts)
    rows = []
    for ticket in tickets:
        customer_id = ticket.get("customer_id")
        if customer_id not in customer_by_id:
            raise ValueError("unknown customer: {}".format(customer_id))
        try:
            priority = PRIORITY[ticket["severity"]]
        except KeyError as error:
            raise ValueError("unknown severity: {}".format(ticket.get("severity"))) from error

        route = resolve_contract_route(ticket, contract_index)
        if route is not None:
            queue_id = route["queue_id"]
            sla_hours = route["sla_hours"]
            routed_by = "contract"
        else:
            queue = choose_queue(ticket, customer_by_id[customer_id], queues)
            queue_id = queue["queue_id"]
            sla_hours = queue["sla_hours"]
            routed_by = "queue"

        rows.append({
            "ticket_id": ticket["ticket_id"],
            "customer_id": customer_id,
            "service_contract_id": ticket.get("service_contract_id"),
            "category": ticket["category"],
            "queue_id": queue_id,
            "priority": priority,
            "routed_by": routed_by,
            "opened_at": ticket["opened_at"],
            "due_at": add_hours(ticket["opened_at"], sla_hours),
        })
    return rows
