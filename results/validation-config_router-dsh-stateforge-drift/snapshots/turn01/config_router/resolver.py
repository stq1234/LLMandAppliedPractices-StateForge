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


def resolve(config, tenant, service):
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")

    defaults = _mapping(config.get("defaults"), "defaults")
    tenants = _mapping(config.get("tenants"), "tenants")
    tenant_routes = _mapping(tenants.get(tenant), "tenant routes")

    names = _candidate_names(service)
    route = None
    for name in names:
        if tenant_routes.get(name) is not None:
            route = tenant_routes[name]
            break
    if route is None:
        for name in names:
            if defaults.get(name) is not None:
                route = defaults[name]
                break
    if route is None:
        raise ValueError("unknown service: " + service)
    if not isinstance(route, dict):
        raise ValueError("invalid route for service: " + service)

    try:
        return {
            "target": route["target"],
            "timeout_seconds": route["timeout_seconds"],
            "retries": route["retries"],
        }
    except KeyError as error:
        raise ValueError(
            "route for service {0} is missing {1}".format(service, error)
        ) from None
