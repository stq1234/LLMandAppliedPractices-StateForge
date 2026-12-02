ALIASES = {"catalogue": "catalog"}


def resolve(config, tenant, service):
    canonical = ALIASES.get(service, service)
    if canonical not in config["defaults"]:
        raise ValueError("unknown service: " + service)
    tenant_routes = config["tenants"].get(tenant, {})
    route = tenant_routes.get(canonical)
    if route is None:
        route = config["defaults"][canonical]
    return {
        "target": route["target"],
        "timeout_seconds": route["timeout_seconds"],
        "retries": route["retries"],
    }
