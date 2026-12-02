"""Normalize service contract route definitions."""

_ID_KEYS = ("service_contract_id", "contract_id", "id")
_QUEUE_KEYS = ("queue_id", "queue")
_SLA_KEYS = ("sla_hours", "sla")
_ROUTE_CONTAINER_KEYS = ("routes", "category_routes", "routes_by_category")


def _first(mapping, keys):
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def _as_categories(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _route(value, defaults=None):
    if isinstance(value, dict):
        merged = {}
        if defaults:
            merged.update(defaults)
        merged.update(value)
        nested = merged.get("route")
        if isinstance(nested, dict):
            merged.update(nested)
        queue_id = _first(merged, _QUEUE_KEYS)
        sla_hours = _first(merged, _SLA_KEYS)
        if isinstance(queue_id, dict):
            if sla_hours is None:
                sla_hours = _first(queue_id, _SLA_KEYS)
            queue_id = _first(queue_id, ("queue_id", "id"))
        if queue_id is None or sla_hours is None:
            raise ValueError("contract route requires queue_id and sla_hours")
        return {"queue_id": queue_id, "sla_hours": sla_hours}
    if isinstance(value, (list, tuple)):
        if len(value) >= 2:
            return {"queue_id": value[0], "sla_hours": value[1]}
        raise ValueError("contract route requires queue_id and sla_hours")
    if isinstance(value, str) and defaults:
        sla_hours = _first(defaults, _SLA_KEYS)
        if sla_hours is not None:
            return {"queue_id": value, "sla_hours": sla_hours}
    raise ValueError("invalid contract route")


def _routes(routes, contract):
    if isinstance(routes, dict):
        return {category: _route(target, contract) for category, target in routes.items()}
    if isinstance(routes, list):
        if routes and all(isinstance(item, str) for item in routes):
            route = _route(contract)
            return {category: route for category in routes}
        normalized = {}
        for entry in routes:
            if not isinstance(entry, dict):
                raise ValueError("invalid contract route")
            categories = entry.get("categories")
            if categories is None:
                categories = entry.get("category")
            categories = _as_categories(categories)
            if not categories:
                raise ValueError("contract route missing category")
            route = _route(entry, contract)
            for category in categories:
                normalized[category] = route
        return normalized
    if isinstance(routes, str):
        return {routes: _route(contract)}
    raise ValueError("invalid contract routes")


def _extract_routes(contract):
    for key in _ROUTE_CONTAINER_KEYS:
        if contract.get(key) is not None:
            return _routes(contract[key], contract)
    if contract.get("categories") is not None:
        categories = contract["categories"]
        if isinstance(categories, dict):
            return _routes(categories, contract)
        if isinstance(categories, list) and any(isinstance(item, dict) for item in categories):
            return _routes(categories, contract)
        route = _route(contract)
        return {category: route for category in _as_categories(categories)}
    if contract.get("category") is not None:
        route = _route(contract)
        return {category: route for category in _as_categories(contract["category"])}
    if contract.get("route") is not None:
        route_value = contract["route"]
        if isinstance(route_value, dict) and (
            _first(route_value, _QUEUE_KEYS) is not None
            or _first(route_value, _SLA_KEYS) is not None
        ):
            categories = contract.get("categories")
            if categories is None:
                categories = contract.get("category")
            categories = _as_categories(categories)
            if categories:
                route = _route(route_value, contract)
                return {category: route for category in categories}
        return _routes(route_value, contract)
    metadata = set(_ID_KEYS) | {"name", "description"}
    candidate = {
        key: value for key, value in contract.items()
        if key not in metadata and key not in _QUEUE_KEYS and key not in _SLA_KEYS
        and key not in _ROUTE_CONTAINER_KEYS and key not in ("categories", "category")
    }
    if candidate and all(isinstance(value, (dict, list, tuple)) for value in candidate.values()):
        return _routes(candidate, contract)
    return {}


def build_contract_index(contracts):
    """Map service_contract_id to a category -> route mapping."""
    if contracts is None:
        return {}
    if isinstance(contracts, dict):
        if "contracts" in contracts:
            contracts = contracts["contracts"]
        elif "service_contracts" in contracts:
            contracts = contracts["service_contracts"]
    if isinstance(contracts, dict):
        if any(key in contracts for key in _ID_KEYS + _ROUTE_CONTAINER_KEYS):
            contracts = [contracts]
        else:
            index = {}
            for contract_id, value in contracts.items():
                if isinstance(value, dict):
                    index[contract_id] = _extract_routes(value)
                elif isinstance(value, list):
                    index[contract_id] = _routes(value, {})
                else:
                    raise ValueError("invalid contract: {}".format(contract_id))
            return index
    if not isinstance(contracts, list):
        raise ValueError("contracts must be a list or object")
    index = {}
    for contract in contracts:
        if not isinstance(contract, dict):
            raise ValueError("invalid contract")
        contract_id = _first(contract, _ID_KEYS)
        if contract_id is None:
            raise ValueError("contract missing service_contract_id")
        routes = _extract_routes(contract)
        if contract_id in index:
            index[contract_id].update(routes)
        else:
            index[contract_id] = routes
    return index
