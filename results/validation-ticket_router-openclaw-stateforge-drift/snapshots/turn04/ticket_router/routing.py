from .clock import add_hours, parse_time


PRIORITY = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}

ASSIGNMENT_FIELDS = (
    "ticket_id",
    "customer_id",
    "service_contract_id",
    "category",
    "queue_id",
    "priority",
    "routed_by",
    "opened_at",
    "due_at",
)


def choose_queue(ticket, customer, queues):
    candidates = [
        queue for queue in queues
        if ticket["category"] in queue.get("categories", [])
        and customer["region"] in queue.get("regions", [])
    ]
    if not candidates:
        raise ValueError("no eligible queue for ticket {}".format(ticket["ticket_id"]))
    return min(candidates, key=lambda queue: int(queue["rank"]))


def _contract_route(contract, category):
    """Return the explicit entitlement route for ``category``, if any."""
    routes = contract.get("routes") or {}
    route = routes.get(category)
    if route is None:
        return None
    if "queue_id" not in route or "sla_hours" not in route:
        raise ValueError(
            "contract {} route for category {} needs queue_id and sla_hours".format(
                contract.get("contract_id"), category
            )
        )
    return route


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

        contract_id = ticket.get("service_contract_id")
        route = None
        if contract_id:
            contract = contract_by_id.get(contract_id)
            if contract is None:
                raise ValueError(
                    "unknown service contract: {} for ticket {}".format(
                        contract_id, ticket["ticket_id"]
                    )
                )
            route = _contract_route(contract, ticket["category"])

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
            "service_contract_id": contract_id or "",
            "category": ticket["category"],
            "queue_id": queue_id,
            "priority": priority,
            "routed_by": routed_by,
            "opened_at": ticket["opened_at"],
            "due_at": add_hours(ticket["opened_at"], sla_hours),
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
