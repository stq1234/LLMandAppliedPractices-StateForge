"""Service contract entitlement routes."""

from collections.abc import Mapping


def index_contracts(contracts):
    """Return ``{service_contract_id: {category: {"queue_id", "sla_hours"}}}``.

    A contract route is an explicit entitlement: it carries both the target
    ``queue_id`` and the ``sla_hours`` to use, so generic region filtering and
    rank selection are bypassed.
    """
    indexed = {}
    for contract in contracts or []:
        if not isinstance(contract, Mapping):
            raise ValueError("service contract entry is not an object: {!r}".format(contract)[:80])
        contract_id = contract.get("service_contract_id")
        if not contract_id:
            raise ValueError("service contract is missing service_contract_id")
        if contract_id in indexed:
            raise ValueError("duplicate service contract: {}".format(contract_id))
        indexed[contract_id] = _contract_routes(contract_id, contract.get("routes"))
    return indexed


def _contract_routes(contract_id, raw_routes):
    if raw_routes is None:
        return {}
    if isinstance(raw_routes, Mapping):
        items = list(raw_routes.items())
    elif isinstance(raw_routes, list):
        items = []
        for route in raw_routes:
            if not isinstance(route, Mapping) or "category" not in route:
                raise ValueError("service contract {} has a route without a category".format(contract_id))
            route = dict(route)
            items.append((route.pop("category"), route))
    else:
        raise ValueError("service contract {} has invalid routes".format(contract_id))

    routes = {}
    for category, route in items:
        if not isinstance(category, str) or not category:
            raise ValueError("service contract {} has an invalid route category".format(contract_id))
        if category in routes:
            raise ValueError("service contract {} repeats route category: {}".format(contract_id, category))
        if not isinstance(route, Mapping):
            raise ValueError("service contract {} route for {} is not an object".format(contract_id, category))
        queue_id = route.get("queue_id")
        if not queue_id:
            raise ValueError("service contract {} route for {} is missing queue_id".format(contract_id, category))
        if "sla_hours" not in route:
            raise ValueError("service contract {} route for {} is missing sla_hours".format(contract_id, category))
        routes[category] = {"queue_id": queue_id, "sla_hours": route["sla_hours"]}
    return routes


def contract_route(contracts_by_id, ticket):
    """Resolve a ticket's contract override, or ``None`` to use generic routing.

    Unknown contract IDs are an error even when the contract would not have a
    route for the ticket's category.
    """
    contract_id = ticket.get("service_contract_id")
    if contract_id is None or contract_id == "":
        return None
    if contract_id not in contracts_by_id:
        raise ValueError("unknown service contract: {}".format(contract_id))
    return contracts_by_id[contract_id].get(ticket["category"])
