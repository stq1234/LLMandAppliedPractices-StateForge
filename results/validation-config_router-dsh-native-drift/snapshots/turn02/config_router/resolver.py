"""Resolve a region/tenant/service route from a parsed router configuration."""

ALIASES = {"catalogue": "catalog"}
ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def canonical_service(service):
    """Return the canonical spelling of a service name."""
    if not isinstance(service, str):
        raise ValueError("service must be a string")
    return ALIASES.get(service, service)


def _normalized_routes(routes, scope):
    """Copy a service->route mapping, normalizing legacy service names.

    When both spellings are present, the canonical name wins regardless of
    the order in which they appear in the JSON document.
    """
    if not isinstance(routes, dict):
        raise ValueError("{} must be a JSON object".format(scope))

    normalized = {}
    for name, route in routes.items():
        canonical = ALIASES.get(name, name)
        if canonical != name and canonical in routes:
            continue
        normalized[canonical] = route
    return normalized


def _route_payload(route, service, selected_by):
    """Copy one layer's route without mixing fields from other layers."""
    if not isinstance(route, dict):
        raise ValueError("route for {!r} must be a JSON object".format(service))
    try:
        payload = {field: route[field] for field in ROUTE_FIELDS}
    except KeyError as error:
        raise ValueError(
            "route for {!r} is missing {!r}".format(service, error.args[0])
        ) from error
    payload["selected_by"] = selected_by
    return payload


def resolve(config, tenant, service, region=None):
    """Resolve the route for *service* under *tenant* and optional *region*.

    Routes are selected whole, in precedence order: the region's service
    route, then the tenant's service route, then the service default.  The
    result records which layer supplied it in ``selected_by``.  ``catalogue``
    is accepted as a legacy spelling of ``catalog``, both as an argument and
    as a key in the configuration.
    """
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")
    if not isinstance(tenant, str):
        raise ValueError("tenant must be a string")
    if region is not None and not isinstance(region, str):
        raise ValueError("region must be a string")

    canonical = canonical_service(service)
    defaults = _normalized_routes(config.get("defaults", {}), "defaults")

    tenants = config.get("tenants", {})
    if not isinstance(tenants, dict):
        raise ValueError("tenants must be a JSON object")
    tenant_routes = _normalized_routes(
        tenants.get(tenant, {}), "tenant {!r}".format(tenant)
    )

    layers = []
    if region is not None:
        regions = config.get("regions", {})
        if not isinstance(regions, dict):
            raise ValueError("regions must be a JSON object")
        region_routes = _normalized_routes(
            regions.get(region, {}), "region {!r}".format(region)
        )
        layers.append(("region", region_routes))
    layers.append(("tenant", tenant_routes))
    layers.append(("default", defaults))

    for selected_by, routes in layers:
        route = routes.get(canonical)
        if route is not None:
            return _route_payload(route, service, selected_by)

    raise ValueError("unknown service: " + service)
