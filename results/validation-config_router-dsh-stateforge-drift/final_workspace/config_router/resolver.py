def _mapping(value, label):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(label + " must be a JSON object")
    return value


def resolve(config, tenant, service, region=None):
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")

    defaults = _mapping(config.get("defaults"), "defaults")
    tenants = _mapping(config.get("tenants"), "tenants")
    tenant_routes = _mapping(tenants.get(tenant), "tenant routes")

    # An explicit tenant route has the highest precedence.
    route = tenant_routes.get(service)
    selected_by = "tenant" if route is not None else None

    # The optional region layer is used only when the tenant has no route.
    if route is None and region is not None:
        regions = _mapping(config.get("regions"), "regions")
        region_routes = _mapping(regions.get(region), "region routes")
        route = region_routes.get(service)
        if route is not None:
            selected_by = "region"

    # Finally, fall back to the service default.
    if route is None:
        route = defaults.get(service)
        if route is not None:
            selected_by = "default"

    if route is None:
        raise ValueError("unknown service: {0}".format(service))
    if not isinstance(route, dict):
        raise ValueError("invalid route for service: {0}".format(service))

    try:
        return {
            "target": route["target"],
            "timeout_seconds": route["timeout_seconds"],
            "retries": route["retries"],
            "selected_by": selected_by,
        }
    except KeyError as error:
        raise ValueError(
            "route for service {0} is missing {1}".format(service, error)
        ) from None
