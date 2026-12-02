"""Resolve the route for a tenant/service pair."""

ALIASES = {"catalogue": "catalog"}
FIELDS = ("target", "timeout_seconds", "retries")


def _candidate_keys(service):
    """Yield the canonical spelling first, followed by legacy aliases."""
    canonical = ALIASES.get(service, service)
    yield canonical
    if service != canonical:
        yield service
    for legacy, current in ALIASES.items():
        if current == canonical and legacy != canonical:
            yield legacy


def _lookup(routes, service):
    if not isinstance(routes, dict):
        return None
    for key in _candidate_keys(service):
        if key in routes:
            return routes[key]
    return None


def resolve(config, tenant, service):
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")

    defaults = config.get("defaults")
    if not isinstance(defaults, dict):
        raise ValueError("config.defaults must be an object")

    tenants = config.get("tenants", {})
    if not isinstance(tenants, dict):
        raise ValueError("config.tenants must be an object")

    tenant_routes = tenants.get(tenant, {})
    if not isinstance(tenant_routes, dict):
        raise ValueError("tenant routes must be an object")

    # A tenant-specific route wins; otherwise fall back to the service default.
    route = _lookup(tenant_routes, service)
    if route is None:
        route = _lookup(defaults, service)
    if route is None:
        raise ValueError("unknown service: " + service)
    if not isinstance(route, dict):
        raise ValueError("route for service " + service + " must be an object")

    return {field: route[field] for field in FIELDS}
