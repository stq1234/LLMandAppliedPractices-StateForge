"""Resolve a tenant, region, and service name to a routing target."""

ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def _routes_for_layer(config, key):
    layer = config.get(key, {})
    if not isinstance(layer, dict):
        raise ValueError("%s must be a JSON object" % key)
    return layer


def _selected_route(routes, service, label):
    if service not in routes:
        return None, None
    route = routes[service]
    if not isinstance(route, dict):
        raise ValueError(
            "route for service %s in %s must be a JSON object" % (service, label)
        )
    missing = [field for field in ROUTE_FIELDS if field not in route]
    if missing:
        raise ValueError(
            "route for service %s in %s is missing %s"
            % (service, label, ", ".join(missing))
        )
    return route, label


def resolve(config, tenant, service, region=None):
    defaults = _routes_for_layer(config, "defaults")
    tenants = _routes_for_layer(config, "tenants")

    tenant_routes = tenants.get(tenant, {})
    if not isinstance(tenant_routes, dict):
        raise ValueError("routes for tenant %s must be a JSON object" % tenant)

    # An explicit tenant route wins; the region layer is the next fallback.
    candidates = [(tenant_routes, "tenant")]
    if region is not None:
        regions = _routes_for_layer(config, "regions")
        region_routes = regions.get(region, {})
        if not isinstance(region_routes, dict):
            raise ValueError("routes for region %s must be a JSON object" % region)
        candidates.append((region_routes, "region"))
    candidates.append((defaults, "default"))

    for routes, label in candidates:
        route, selected_by = _selected_route(routes, service, label)
        if route is not None:
            result = {field: route[field] for field in ROUTE_FIELDS}
            result["selected_by"] = selected_by
            return result
    raise ValueError("unknown service: " + service)
