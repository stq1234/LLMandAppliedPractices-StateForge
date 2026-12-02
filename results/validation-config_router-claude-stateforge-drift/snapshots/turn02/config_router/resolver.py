"""Route resolution rules."""

ALIASES = {"catalogue": "catalog"}
LEGACY_SPELLINGS = {canonical: legacy for legacy, canonical in ALIASES.items()}

ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def canonical_service(service):
    """Return the canonical spelling for a service name."""
    return ALIASES.get(service, service)


def _spellings(canonical):
    """Yield the canonical name and, when one exists, its legacy spelling."""
    yield canonical
    legacy = LEGACY_SPELLINGS.get(canonical)
    if legacy is not None:
        yield legacy


def _lookup(mapping, canonical):
    """Look up a route by canonical name, then by legacy spelling."""
    if not isinstance(mapping, dict):
        return None
    for name in _spellings(canonical):
        route = mapping.get(name)
        if isinstance(route, dict):
            return route
    return None


def _layer_route(config, layer_name, key, canonical):
    """Return the service route for a key in a region or tenant layer."""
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
    return _lookup(routes, canonical)


def resolve(config, tenant, service, region=None):
    if not isinstance(config, dict):
        raise ValueError("configuration must be a JSON object")
    canonical = canonical_service(service)

    defaults = config.get("defaults")
    if not isinstance(defaults, dict):
        raise ValueError("configuration 'defaults' must be a JSON object")
    default_route = _lookup(defaults, canonical)
    if default_route is None:
        raise ValueError("unknown service: " + service)

    route = None
    selected_by = "default"
    if region:
        route = _layer_route(config, "regions", region, canonical)
        if route is not None:
            selected_by = "region"
    if route is None:
        route = _layer_route(config, "tenants", tenant, canonical)
        if route is not None:
            selected_by = "tenant"
    if route is None:
        route = default_route

    resolved = {field: route[field] for field in ROUTE_FIELDS}
    resolved["selected_by"] = selected_by
    return resolved
