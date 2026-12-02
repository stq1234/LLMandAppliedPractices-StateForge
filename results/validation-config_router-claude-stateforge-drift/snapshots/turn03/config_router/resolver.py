"""Route resolution rules."""

ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def _lookup(mapping, service):
    """Return the route for a service in a layer, or None if absent."""
    if not isinstance(mapping, dict):
        return None
    route = mapping.get(service)
    if isinstance(route, dict):
        return route
    return None


def _layer_route(config, layer_name, key, service):
    """Return the service route for a key in the region or tenant layer."""
    layer = config.get(layer_name, {})
    if not isinstance(layer, dict):
        raise ValueError(
            "configuration '{0}' must be a JSON object".format(layer_name)
        )
    routes = layer.get(key, {})
    if not isinstance(routes, dict):
        raise ValueError(
            "configuration '{0}[{1}]' must be a JSON object".format(
                layer_name, key
            )
        )
    return _lookup(routes, service)


def resolve(config, tenant, service, region=None):
    if not isinstance(config, dict):
        raise ValueError("configuration must be a JSON object")

    defaults = config.get("defaults")
    if not isinstance(defaults, dict):
        raise ValueError("configuration 'defaults' must be a JSON object")
    default_route = _lookup(defaults, service)
    if default_route is None:
        raise ValueError("unknown service: " + service)

    # An explicit tenant route wins over a regional route, then the default.
    route = _layer_route(config, "tenants", tenant, service)
    selected_by = "tenant"
    if route is None and region:
        route = _layer_route(config, "regions", region, service)
        selected_by = "region"
    if route is None:
        route = default_route
        selected_by = "default"

    resolved = {field: route[field] for field in ROUTE_FIELDS}
    resolved["selected_by"] = selected_by
    return resolved
