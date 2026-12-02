"""Resolve a tenant/service route from a parsed router configuration."""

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


def _route_payload(route, service):
    if not isinstance(route, dict):
        raise ValueError("route for {!r} must be a JSON object".format(service))
    try:
        return {field: route[field] for field in ROUTE_FIELDS}
    except KeyError as error:
        raise ValueError(
            "route for {!r} is missing {!r}".format(service, error.args[0])
        ) from error


def resolve(config, tenant, service):
    """Resolve the route for *service* under *tenant*.

    A route defined for the tenant is used as-is.  Otherwise the service
    default is used.  ``catalogue`` is accepted as a legacy spelling of
    ``catalog``, both as an argument and as a key in the configuration.
    """
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")
    if not isinstance(tenant, str):
        raise ValueError("tenant must be a string")

    canonical = canonical_service(service)
    defaults = _normalized_routes(config.get("defaults", {}), "defaults")

    tenants = config.get("tenants", {})
    if not isinstance(tenants, dict):
        raise ValueError("tenants must be a JSON object")
    tenant_routes = _normalized_routes(
        tenants.get(tenant, {}), "tenant {!r}".format(tenant)
    )

    route = tenant_routes.get(canonical)
    if route is None:
        if canonical not in defaults:
            raise ValueError("unknown service: " + service)
        route = defaults[canonical]

    return _route_payload(route, service)
