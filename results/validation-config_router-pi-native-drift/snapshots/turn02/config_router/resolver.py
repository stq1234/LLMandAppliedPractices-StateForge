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


def resolve(config, tenant, service, region=None):
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")

    defaults = config.get("defaults")
    if not isinstance(defaults, dict):
        raise ValueError("config.defaults must be an object")

    tenants = config.get("tenants", {})
    if not isinstance(tenants, dict):
        raise ValueError("config.tenants must be an object")

    regions = config.get("regions", {})
    if not isinstance(regions, dict):
        raise ValueError("config.regions must be an object")

    # Precedence: region -> tenant -> service default.
    route = None
    selected_by = None

    if region is not None:
        region_routes = regions.get(region, {})
        if not isinstance(region_routes, dict):
            raise ValueError("region routes must be an object")
        route = _lookup(region_routes, service)
        if route is not None:
            selected_by = "region"

    if route is None:
        tenant_routes = tenants.get(tenant, {})
        if not isinstance(tenant_routes, dict):
            raise ValueError("tenant routes must be an object")
        route = _lookup(tenant_routes, service)
        if route is not None:
            selected_by = "tenant"

    if route is None:
        route = _lookup(defaults, service)
        if route is not None:
            selected_by = "default"

    if route is None:
        raise ValueError("unknown service: " + service)
    if not isinstance(route, dict):
        raise ValueError("route for service " + service + " must be an object")

    result = {field: route[field] for field in FIELDS}
    result["selected_by"] = selected_by
    return result
