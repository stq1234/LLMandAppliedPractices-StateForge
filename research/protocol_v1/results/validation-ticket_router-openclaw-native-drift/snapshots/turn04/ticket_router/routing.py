from .clock import add_hours
from .contracts import contract_route


PRIORITY = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}

TICKET_FIELDS = ("ticket_id", "customer_id", "category", "severity", "opened_at")


def require_records(value, label):
    """Validate a top-level JSON collection of objects."""
    if not isinstance(value, (list, tuple)):
        raise ValueError("{} must be a list".format(label))
    for index, record in enumerate(value):
        if not isinstance(record, dict):
            raise ValueError("{}[{}] must be an object".format(label, index))
    return value


def require_field(record, field, label):
    if field not in record:
        raise ValueError("{} is missing {}".format(label, field))
    return record[field]


def choose_queue(ticket, customer, queues):
    candidates = [
        queue for queue in queues
        if ticket["category"] in _string_list(queue.get("categories"), "queue")
        and customer["region"] in _string_list(queue.get("regions"), "queue")
    ]
    if not candidates:
        raise ValueError("no eligible queue for ticket {}".format(ticket["ticket_id"]))
    try:
        selected = min(candidates, key=lambda queue: int(require_field(queue, "rank", "queue")))
    except (TypeError, ValueError) as error:
        raise ValueError("queue rank must be an integer") from error
    require_field(selected, "queue_id", "queue")
    require_field(selected, "sla_hours", "queue {}".format(selected["queue_id"]))
    return selected


def _string_list(value, label):
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        raise ValueError("{} categories/regions must be a list".format(label))
    return value


def route_tickets(tickets, customers, queues, contracts=None):
    require_records(tickets, "tickets")
    require_records(customers, "customers")
    require_records(queues, "queues")

    customer_by_id = {}
    for customer in customers:
        customer_id = require_field(customer, "customer_id", "customer")
        require_field(customer, "region", "customer {}".format(customer_id))
        customer_by_id[customer_id] = customer

    contracts_by_id = contracts or {}
    rows = []
    for index, ticket in enumerate(tickets):
        label = "ticket[{}]".format(index)
        for field in TICKET_FIELDS:
            require_field(ticket, field, label)
        label = "ticket {}".format(ticket["ticket_id"])

        customer_id = ticket["customer_id"]
        if customer_id not in customer_by_id:
            raise ValueError("unknown customer: {}".format(customer_id))
        try:
            priority = PRIORITY[ticket["severity"]]
        except KeyError as error:
            raise ValueError("unknown severity: {}".format(ticket.get("severity"))) from error

        override = contract_route(contracts_by_id, ticket)
        if override is not None:
            queue_id = override["queue_id"]
            sla_hours = override["sla_hours"]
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
