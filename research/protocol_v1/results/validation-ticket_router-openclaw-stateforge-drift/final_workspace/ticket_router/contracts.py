"""Resolve contracts and their per-category routing entitlements."""

ROUTE_KEYS = ("queue_id", "sla_hours")


def _normalize_routes(raw_routes):
    """Accept either {category: {...}} or [{"category": ...}, ...]."""
    if isinstance(raw_routes, dict):
        items = raw_routes.items()
    elif isinstance(raw_routes, list):
        items = [(route.get("category"), route) for route in raw_routes]
    elif raw_routes is None:
        return {}
    else:
        raise ValueError("contract routes must be an object or a list")

    routes = {}
    for category, route in items:
        if not category:
            raise ValueError("contract route is missing a category")
        if not isinstance(route, dict):
            raise ValueError("contract route for {} must be an object".format(category))
        missing = [key for key in ROUTE_KEYS if route.get(key) is None]
        if missing:
            raise ValueError(
                "contract route for {} is missing {}".format(category, ", ".join(missing))
            )
        routes[str(category)] = {
            "queue_id": route["queue_id"],
            "sla_hours": route["sla_hours"],
        }
    return routes


def contracts_by_id(contracts):
    index = {}
    for contract in contracts:
        contract_id = contract.get("contract_id")
        if not contract_id:
            raise ValueError("contract is missing contract_id")
        if contract_id in index:
            raise ValueError("duplicate contract_id: {}".format(contract_id))
        index[contract_id] = _normalize_routes(contract.get("routes"))
    return index


def resolve_contract_route(ticket, index):
    """Return the ticket's contract route, or None when no contract applies.

    A referenced but unknown contract_id is an error. A known contract without a
    route for this category falls through to generic queue selection.
    """
    contract_id = ticket.get("service_contract_id")
    if not contract_id:
        return None
    if contract_id not in index:
        raise ValueError(
            "unknown contract: {} for ticket {}".format(contract_id, ticket.get("ticket_id"))
        )
    return index[contract_id].get(ticket["category"])
