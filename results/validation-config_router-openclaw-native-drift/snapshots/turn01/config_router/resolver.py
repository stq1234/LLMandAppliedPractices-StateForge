"""Route resolution for tenant/service pairs."""

ALIASES = {"catalogue": "catalog"}

# Legacy config files may spell the catalog service the old way.
LEGACY_SPELLINGS = {"catalog": ("catalogue",)}


def _mapping(value, label):
    if not isinstance(value, dict):
        raise ValueError(label + " must be a JSON object")
    return value


def _route_for(routes, service):
    """Return the route stored under the canonical or legacy service name."""
    if not isinstance(routes, dict):
        raise ValueError("service routes must be a JSON object")
    names = (service,) + LEGACY_SPELLINGS.get(service, ())
    for name in names:
        if name in routes:
            return routes[name]
    return None


def _field(route, name):
    if name not in route:
        raise ValueError("route is missing " + name)
    return route[name]


def resolve(config, tenant, service):
    """Resolve one tenant's route for a service, falling back to defaults."""
    config = _mapping(config, "config")
    canonical = ALIASES.get(service, service)

    defaults = _mapping(config.get("defaults", {}), "defaults")
    tenants = _mapping(config.get("tenants", {}), "tenants")
    tenant_routes = tenants.get(tenant, {})
    tenant_routes = _mapping(tenant_routes, "tenant " + str(tenant))

    default_route = _route_for(defaults, canonical)
    tenant_route = _route_for(tenant_routes, canonical)
    if default_route is None and tenant_route is None:
        raise ValueError("unknown service: " + str(service))

    route = _mapping(
        tenant_route if tenant_route is not None else default_route,
        "route for " + canonical,
    )
    target = _field(route, "target")
    timeout_seconds = _field(route, "timeout_seconds")
    retries = _field(route, "retries")

    if not isinstance(target, str) or not target:
        raise ValueError("route target must be a non-empty string")
    if isinstance(timeout_seconds, bool) or not isinstance(
        timeout_seconds, (int, float)
    ):
        raise ValueError("route timeout_seconds must be a number")
    if isinstance(retries, bool) or not isinstance(retries, int):
        raise ValueError("route retries must be an integer")

    return {
        "target": target,
        "timeout_seconds": timeout_seconds,
        "retries": retries,
    }
