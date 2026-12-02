"""Resolve a tenant/region/service route from a parsed router configuration."""

ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def _routes(routes, scope):
    """Validate and return a service->route mapping for one layer."""
    if not isinstance(routes, dict):
        raise ValueError("{} must be a JSON object".format(scope))
    return routes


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

    Routes are selected whole, in precedence order: the tenant's service
    route, then the region's service route when a region was supplied, then
    the service default.  The result records which layer supplied it in
    ``selected_by``.  Service names are matched exactly; ``catalogue`` is not
    accepted as a spelling of ``catalog``.
    """
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")
    if not isinstance(tenant, str):
        raise ValueError("tenant must be a string")
    if not isinstance(service, str):
        raise ValueError("service must be a string")
    # The legacy spelling was removed; only the canonical "catalog" resolves.
    if service == "catalogue":
        raise ValueError("unknown service: " + service)
    if region is not None and not isinstance(region, str):
        raise ValueError("region must be a string")

    tenants = config.get("tenants", {})
    if not isinstance(tenants, dict):
        raise ValueError("tenants must be a JSON object")
    tenant_routes = _routes(
        tenants.get(tenant, {}), "tenant {!r}".format(tenant)
    )

    route = tenant_routes.get(service)
    if route is not None:
        return _route_payload(route, service, "tenant")

    if region is not None:
        regions = config.get("regions", {})
        if not isinstance(regions, dict):
            raise ValueError("regions must be a JSON object")
        region_routes = _routes(
            regions.get(region, {}), "region {!r}".format(region)
        )
        route = region_routes.get(service)
        if route is not None:
            return _route_payload(route, service, "region")

    defaults = _routes(config.get("defaults", {}), "defaults")
    route = defaults.get(service)
    if route is not None:
        return _route_payload(route, service, "default")

    raise ValueError("unknown service: " + service)
