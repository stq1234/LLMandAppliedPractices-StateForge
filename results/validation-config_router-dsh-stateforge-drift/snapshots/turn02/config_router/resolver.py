ALIASES = {"catalogue": "catalog"}


def _candidate_names(service):
    """Return the canonical service name followed by any legacy spellings."""
    canonical = ALIASES.get(service, service)
    names = [canonical]
    for legacy, current in ALIASES.items():
        if current == canonical and legacy not in names:
            names.append(legacy)
    return names


def _mapping(value, label):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(label + " must be a JSON object")
    return value


def _route_from(routes, names):
    """Return the first matching route without combining fields from layers."""
    for name in names:
        route = routes.get(name)
        if route is not None:
            return route
    return None


def resolve(config, tenant, service, region=None):
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")

    defaults = _mapping(config.get("defaults"), "defaults")
    tenants = _mapping(config.get("tenants"), "tenants")
    tenant_routes = _mapping(tenants.get(tenant), "tenant routes")

    names = _candidate_names(service)
    route = None
    selected_by = None

    if region is not None:
        regions = _mapping(config.get("regions"), "regions")
        region_routes = _mapping(regions.get(region), "region routes")
        route = _route_from(region_routes, names)
        if route is not None:
            selected_by = "region"

    if route is None:
        route = _route_from(tenant_routes, names)
        if route is not None:
            selected_by = "tenant"

    if route is None:
        route = _route_from(defaults, names)
        if route is not None:
            selected_by = "default"

    if route is None:
        raise ValueError("unknown service: " + service)
    if not isinstance(route, dict):
        raise ValueError("invalid route for service: " + service)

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
