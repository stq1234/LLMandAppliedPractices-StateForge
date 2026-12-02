def _find_route(routes, service):
    if not isinstance(routes, dict):
        return None
    return routes.get(service)


def resolve(config, tenant, service, region=None):
    route = None
    selected_by = None

    tenant_routes = config.get("tenants", {}).get(tenant, {})
    route = _find_route(tenant_routes, service)
    if route is not None:
        selected_by = "tenant"

    if route is None and region is not None:
        region_routes = config.get("regions", {}).get(region, {})
        route = _find_route(region_routes, service)
        if route is not None:
            selected_by = "region"

    if route is None:
        route = _find_route(config.get("defaults", {}), service)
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
