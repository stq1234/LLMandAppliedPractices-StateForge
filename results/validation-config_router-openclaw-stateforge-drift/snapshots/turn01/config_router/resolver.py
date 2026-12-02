"""Resolve a tenant and service name to a routing target."""

ALIASES = {"catalogue": "catalog"}
ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def canonical_service(service):
    return ALIASES.get(service, service)


def _route_for(routes, service):
    if not isinstance(routes, dict):
        return None
    if service in routes:
        return routes[service]
    for legacy, canonical in ALIASES.items():
        if canonical == service and legacy in routes:
            return routes[legacy]
    return None


def resolve(config, tenant, service):
    canonical = canonical_service(service)
    defaults = config.get("defaults", {})
    tenants = config.get("tenants", {})
    if not isinstance(defaults, dict):
        raise ValueError("defaults must be a JSON object")
    if not isinstance(tenants, dict):
        raise ValueError("tenants must be a JSON object")

    tenant_routes = tenants.get(tenant, {})
    if not isinstance(tenant_routes, dict):
        raise ValueError("routes for tenant %s must be a JSON object" % tenant)

    route = _route_for(tenant_routes, canonical)
    if route is None:
        route = _route_for(defaults, canonical)
    if route is None:
        raise ValueError("unknown service: " + service)
    if not isinstance(route, dict):
        raise ValueError("route for service %s must be a JSON object" % canonical)

    missing = [field for field in ROUTE_FIELDS if field not in route]
    if missing:
        raise ValueError(
            "route for service %s is missing %s" % (canonical, ", ".join(missing))
        )
    return {field: route[field] for field in ROUTE_FIELDS}
