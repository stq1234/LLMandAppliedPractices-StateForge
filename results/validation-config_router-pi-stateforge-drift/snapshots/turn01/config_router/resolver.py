ALIASES = {"catalogue": "catalog"}


def _canonical(service):
    return ALIASES.get(service, service)


def _find_route(routes, service):
    if not isinstance(routes, dict):
        return None
    if service in routes:
        return routes[service]
    for name, route in routes.items():
        if _canonical(name) == service:
            return route
    return None


def resolve(config, tenant, service):
    canonical = _canonical(service)
    tenants = config.get("tenants", {})
    tenant_routes = tenants.get(tenant, {})
    route = _find_route(tenant_routes, canonical)
    if route is None:
        route = _find_route(config.get("defaults", {}), canonical)
    if route is None:
        raise ValueError("unknown service: " + service)
    return {
        "target": route["target"],
        "timeout_seconds": route["timeout_seconds"],
        "retries": route["retries"],
    }
