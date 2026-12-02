from .clock import add_hours


PRIORITY = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}
ROUTED_BY_CONTRACT = "contract"
ROUTED_BY_QUEUE = "queue"


def choose_queue(ticket, customer, queues):
    candidates = [
        queue for queue in queues
        if ticket["category"] in queue.get("categories", [])
        and customer["region"] in queue.get("regions", [])
    ]
    if not candidates:
        raise ValueError("no eligible queue for ticket {}".format(ticket["ticket_id"]))
    return min(candidates, key=lambda queue: int(queue["rank"]))


def contract_route(ticket, contracts):
    """Return the contract route for this ticket's category, or None.

    A contract route is an explicit entitlement: it supplies queue_id and
    sla_hours directly and is not subject to the generic region filter.
    """
    contract_id = ticket.get("service_contract_id")
    if contract_id is None:
        return None
    try:
        contract = contracts[contract_id]
    except KeyError:
        raise ValueError(
            "unknown contract: {} for ticket {}".format(contract_id, ticket["ticket_id"])
        ) from None
    route = contract.get("routes", {}).get(ticket["category"])
    if route is None:
        return None
    try:
        return route["queue_id"], route["sla_hours"]
    except KeyError as error:
        raise ValueError(
            "contract {} route for category {} is missing {}".format(
                contract_id, ticket["category"], error.args[0]
            )
        ) from None


def route_tickets(tickets, customers, queues, contracts=None):
    """Route tickets, returning assignment rows in input order.

    ``contracts`` maps contract_id to a contract with a category ``routes``
    object. A matching contract route wins over generic selection; otherwise
    the lowest-rank queue matching category and region is used.
    """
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
        entitlement = contract_route(ticket, contract_by_id)
        if entitlement is not None:
            queue_id, sla_hours = entitlement
            routed_by = ROUTED_BY_CONTRACT
        else:
            queue = choose_queue(ticket, customer_by_id[customer_id], queues)
            queue_id, sla_hours = queue["queue_id"], queue["sla_hours"]
            routed_by = ROUTED_BY_QUEUE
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
