"""Service contract route normalization.

A contract maps a ticket category to an explicit queue and SLA.  Input files
are JSON, and the router accepts the common ways of expressing that mapping:
``routes``/``category_routes`` as a list of route objects or as an object keyed
by category, one contract object per category, and the same shapes under a
top-level object keyed by service contract ID.
"""

META_KEYS = {
    "service_contract_id",
    "contract_id",
    "routes",
    "category_routes",
    "service_routes",
    "entitlements",
    "categories",
    "category",
    "queue_id",
    "queue",
    "route",
    "sla_hours",
    "sla",
    "name",
    "description",
}


def _categories(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [item for item in value if isinstance(item, str)]
    return []


def _coerce_route(value, default_sla=None):
    """Return {"queue_id", "sla_hours"} for a route-like value, else None."""
    if isinstance(value, str):
        return {"queue_id": value, "sla_hours": default_sla}
    if not isinstance(value, dict):
        return None

    route = dict(value)
    # Accept a nested route/queue object as well as flat queue_id/sla_hours.
    for nested_key in ("queue", "route"):
        nested = route.get(nested_key)
        if isinstance(nested, dict):
            for key, item in nested.items():
                route.setdefault(key, item)

    queue_id = route.get("queue_id")
    if isinstance(queue_id, dict):
        queue_id = queue_id.get("queue_id")
    if queue_id is None:
        queue_id = route.get("queue")
    if isinstance(queue_id, dict):
        queue_id = queue_id.get("queue_id")
    if queue_id is None:
        return None

    sla_hours = route.get("sla_hours", route.get("sla", default_sla))
    return {"queue_id": queue_id, "sla_hours": sla_hours}


def _add_route(routes, categories, route):
    for category in _categories(categories):
        routes[category] = {
            "queue_id": route["queue_id"],
            "sla_hours": route["sla_hours"],
        }


def _routes_from_source(source, default_sla=None):
    """Normalize a route collection into {category: {queue_id, sla_hours}}."""
    routes = {}
    if isinstance(source, list):
        for item in source:
            if not isinstance(item, dict):
                continue
            categories = item.get("category", item.get("categories"))
            route = _coerce_route(item, default_sla)
            if categories is not None and route is not None:
                _add_route(routes, categories, route)
    elif isinstance(source, dict):
        categories = source.get("category", source.get("categories"))
        if categories is not None and ("queue_id" in source or "queue" in source):
            route = _coerce_route(source, default_sla)
            if route is not None:
                _add_route(routes, categories, route)
        else:
            for category, value in source.items():
                route = _coerce_route(value, default_sla)
                if route is not None:
                    _add_route(routes, category, route)
    return routes


def _routes_for_contract(contract):
    routes = {}
    default_sla = contract.get("sla_hours", contract.get("sla"))

    for key in ("routes", "category_routes", "service_routes", "entitlements"):
        if key in contract:
            routes.update(_routes_from_source(contract[key], default_sla))

    categories = contract.get("categories")
    if isinstance(categories, (list, dict)):
        routes.update(_routes_from_source(categories, default_sla))

    # A flat contract record can describe one category route directly.
    category = contract.get("category")
    if category is None and isinstance(categories, str):
        category = categories
    if category is None and isinstance(categories, list) and all(isinstance(item, str) for item in categories):
        category = categories
    if category is not None and ("queue_id" in contract or "queue" in contract):
        route = _coerce_route(contract, default_sla)
        if route is not None:
            _add_route(routes, category, route)

    # Also accept an object whose remaining keys are category names.
    for key, value in contract.items():
        if key in META_KEYS:
            continue
        if isinstance(value, dict) and ("queue_id" in value or "queue" in value):
            route = _coerce_route(value, default_sla)
            if route is not None:
                _add_route(routes, key, route)

    return routes


def _looks_like_contract(value):
    return any(key in value for key in META_KEYS)


def index_contracts(contracts):
    """Build {service_contract_id: {category: route}}.

    Unknown contract IDs are detected by the caller via a missing key.  A known
    contract with an empty route map is valid and falls back to queue routing.
    """
    if contracts is None:
        return {}
    if isinstance(contracts, dict):
        for wrapper in ("contracts", "service_contracts"):
            if wrapper in contracts:
                contracts = contracts[wrapper]
                break
    if isinstance(contracts, list):
        entries = contracts
    elif isinstance(contracts, dict):
        if _looks_like_contract(contracts):
            entries = [contracts]
        else:
            entries = []
            for contract_id, value in contracts.items():
                if isinstance(value, dict):
                    entry = dict(value)
                    entry.setdefault("service_contract_id", contract_id)
                    entries.append(entry)
                elif isinstance(value, list):
                    entries.append({"service_contract_id": contract_id, "routes": value})
                else:
                    entries.append({"service_contract_id": contract_id, "routes": value})
    else:
        raise ValueError("contracts must be a JSON list or object")

    index = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        contract_id = entry.get("service_contract_id")
        if contract_id is None:
            contract_id = entry.get("contract_id")
        if contract_id is None:
            continue
        index.setdefault(str(contract_id), {}).update(_routes_for_contract(entry))
    return index
