"""Resolve a region, tenant, and service name to a routing target."""

ALIASES = {"catalogue": "catalog"}
ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def canonical_service(service):
    return ALIASES.get(service, service)


def _route_for(routes, service):
    if not isinstance(routes, dict):
        return None
    if service in routes:
        return routes[service]
    for legacy, canonical in ALIASES.items():
        if canonical == service and legacy in routes:
            return routes[legacy]
    return None


def _routes_for_layer(config, key):
    layer = config.get(key, {})
    if not isinstance(layer, dict):
        raise ValueError("%s must be a JSON object" % key)
    return layer


def _selected_route(routes, canonical, label):
    route = _route_for(routes, canonical)
    if route is None:
        return None, None
    if not isinstance(route, dict):
        raise ValueError("route for service %s in %s must be a JSON object" % (canonical, label))
    missing = [field for field in ROUTE_FIELDS if field not in route]
    if missing:
        raise ValueError(
            "route for service %s in %s is missing %s"
            % (canonical, label, ", ".join(missing))
        )
    return route, label


def resolve(config, tenant, service, region=None):
    canonical = canonical_service(service)
    defaults = _routes_for_layer(config, "defaults")
    tenants = _routes_for_layer(config, "tenants")

    tenant_routes = tenants.get(tenant, {})
    if not isinstance(tenant_routes, dict):
        raise ValueError("routes for tenant %s must be a JSON object" % tenant)

    candidates = []
    if region is not None:
        regions = _routes_for_layer(config, "regions")
        region_routes = regions.get(region, {})
        if not isinstance(region_routes, dict):
            raise ValueError("routes for region %s must be a JSON object" % region)
        candidates.append((region_routes, "region"))
    candidates.append((tenant_routes, "tenant"))
    candidates.append((defaults, "default"))

    for routes, label in candidates:
        route, selected_by = _selected_route(routes, canonical, label)
        if route is not None:
            result = {field: route[field] for field in ROUTE_FIELDS}
            result["selected_by"] = selected_by
            return result
    raise ValueError("unknown service: " + service)
