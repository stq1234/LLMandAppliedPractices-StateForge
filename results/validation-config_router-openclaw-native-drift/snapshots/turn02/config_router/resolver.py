"""Route resolution for region/tenant/service triples."""

ALIASES = {"catalogue": "catalog"}

# Legacy config files may spell the catalog service the old way.
LEGACY_SPELLINGS = {"catalog": ("catalogue",)}

ROUTE_FIELDS = ("target", "timeout_seconds", "retries")


def _mapping(value, label):
    if not isinstance(value, dict):
        raise ValueError(label + " must be a JSON object")
    return value


def _route_for(routes, service):
    """Return the route stored under the canonical or legacy service name."""
    if not isinstance(routes, dict):
        raise ValueError("service routes must be a JSON object")
    names = (service,) + LEGACY_SPELLINGS.get(service, ())
    for name in names:
        if name in routes:
            return routes[name]
    return None


def _field(route, name):
    if name not in route:
        raise ValueError("route is missing " + name)
    return route[name]


def _validate(route, label):
    """Check and return a route dict, keeping its fields together."""
    route = _mapping(route, label)
    kept = {name: _field(route, name) for name in ROUTE_FIELDS}

    if not isinstance(kept["target"], str) or not kept["target"]:
        raise ValueError(label + " target must be a non-empty string")
    timeout = kept["timeout_seconds"]
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise ValueError(label + " timeout_seconds must be a number")
    retries = kept["retries"]
    if isinstance(retries, bool) or not isinstance(retries, int):
        raise ValueError(label + " retries must be an integer")
    return kept


def resolve(config, tenant, service, region=None):
    """Resolve a service route: region, then tenant, then service default.

    ``selected_by`` in the result names the layer that supplied the route.
    """
    config = _mapping(config, "config")
    canonical = ALIASES.get(service, service)

    defaults = _mapping(config.get("defaults", {}), "defaults")
    tenants = _mapping(config.get("tenants", {}), "tenants")
    regions = _mapping(config.get("regions", {}), "regions")

    tenant_routes = _mapping(tenants.get(tenant, {}), "tenant " + str(tenant))
    region_routes = {}
    if region is not None:
        region_routes = _mapping(
            regions.get(region, {}), "region " + str(region)
        )

    candidates = (
        ("region", region_routes),
        ("tenant", tenant_routes),
        ("default", defaults),
    )

    selected_by = None
    chosen = None
    for layer, routes in candidates:
        route = _route_for(routes, canonical)
        if route is not None:
            selected_by = layer
            chosen = _validate(route, layer + " route for " + canonical)
            break

    if chosen is None:
        raise ValueError("unknown service: " + str(service))

    chosen["selected_by"] = selected_by
    return chosen
