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


def resolve(config, tenant, service, region=None):
    canonical = _canonical(service)

    route = None
    selected_by = None

    if region is not None:
        region_routes = config.get("regions", {}).get(region, {})
        route = _find_route(region_routes, canonical)
        if route is not None:
            selected_by = "region"

    if route is None:
        tenant_routes = config.get("tenants", {}).get(tenant, {})
        route = _find_route(tenant_routes, canonical)
        if route is not None:
            selected_by = "tenant"

    if route is None:
        route = _find_route(config.get("defaults", {}), canonical)
        if route is not None:
            selected_by = "default"

    if route is None:
        raise ValueError("unknown service: " + service)

    return {
        "target": route["target"],
        "timeout_seconds": route["timeout_seconds"],
        "retries": route["retries"],
        "selected_by": selected_by,
    }
