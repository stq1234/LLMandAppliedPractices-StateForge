ALIASES = {"catalogue": "catalog"}


FIELDS = ("target", "timeout_seconds", "retries")


def _route(source, service):
    if not isinstance(source, dict):
        raise ValueError("route for service is not an object: " + service)
    missing = [field for field in FIELDS if field not in source]
    if missing:
        raise ValueError(
            "route for service " + service + " is missing " + ", ".join(missing)
        )
    return {field: source[field] for field in FIELDS}


def resolve(config, tenant, service):
    canonical = ALIASES.get(service, service)
    defaults = config["defaults"]
    if canonical not in defaults:
        raise ValueError("unknown service: " + service)
    tenant_routes = config["tenants"].get(tenant, {})
    if not isinstance(tenant_routes, dict):
        raise ValueError("routes for tenant are not an object: " + tenant)
    route = tenant_routes.get(canonical)
    if route is None:
        route = defaults[canonical]
    return _route(route, canonical)
