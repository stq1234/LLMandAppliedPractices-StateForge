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


def _routes_for(section, name, label):
    if section is None:
        return None
    routes = section.get(name)
    if routes is None:
        return None
    if not isinstance(routes, dict):
        raise ValueError("routes for " + label + " are not an object: " + name)
    return routes


def resolve(config, tenant, service, region=None):
    canonical = ALIASES.get(service, service)
    defaults = config["defaults"]
    if canonical not in defaults:
        raise ValueError("unknown service: " + service)

    region_routes = _routes_for(config.get("regions"), region, "region")
    if region_routes is not None and canonical in region_routes:
        route, selected_by = region_routes[canonical], "region"
    else:
        tenant_routes = _routes_for(config["tenants"], tenant, "tenant")
        if tenant_routes is not None and canonical in tenant_routes:
            route, selected_by = tenant_routes[canonical], "tenant"
        else:
            route, selected_by = defaults[canonical], "default"

    resolved = _route(route, canonical)
    resolved["selected_by"] = selected_by
    return resolved
