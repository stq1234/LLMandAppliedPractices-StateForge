from .clock import add_hours
from .contracts import index_contracts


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


def route_tickets(tickets, customers, queues, contracts=None):
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    contract_routes = index_contracts(contracts)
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
        contract_route = None
        if service_contract_id not in (None, ""):
            routes = contract_routes.get(str(service_contract_id))
            if routes is None:
                raise ValueError("unknown service contract: {}".format(service_contract_id))
            contract_route = routes.get(ticket["category"])

        if contract_route is not None:
            queue_id = contract_route.get("queue_id")
            sla_hours = contract_route.get("sla_hours")
            if queue_id is None or sla_hours is None:
                raise ValueError(
                    "contract {} route for category {} is missing queue_id or sla_hours".format(
                        service_contract_id, ticket["category"]
                    )
                )
            routed_by = "contract"
        else:
            queue = choose_queue(ticket, customer_by_id[customer_id], queues)
            queue_id = queue["queue_id"]
            sla_hours = queue["sla_hours"]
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
