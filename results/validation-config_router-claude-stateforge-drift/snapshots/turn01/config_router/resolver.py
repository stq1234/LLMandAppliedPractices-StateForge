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
        if name in mapping:
            return mapping[name]
    return None


def resolve(config, tenant, service):
    if not isinstance(config, dict):
        raise ValueError("configuration must be a JSON object")
    canonical = canonical_service(service)

    defaults = config.get("defaults")
    default_route = _lookup(defaults, canonical)
    if not isinstance(default_route, dict):
        raise ValueError("unknown service: " + service)

    tenants = config.get("tenants", {})
    if not isinstance(tenants, dict):
        raise ValueError("configuration 'tenants' must be a JSON object")
    tenant_routes = tenants.get(tenant, {})
    route = _lookup(tenant_routes, canonical)
    if not isinstance(route, dict):
        route = default_route

    return {field: route[field] for field in ROUTE_FIELDS}
