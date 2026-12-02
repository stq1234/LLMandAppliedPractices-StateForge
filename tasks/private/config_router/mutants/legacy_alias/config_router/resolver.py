ALIASES = {"catalogue": "catalog"}


def resolve(config, tenant, service, region=None):
    canonical = ALIASES.get(service, service)
    if canonical not in config["defaults"]:
        raise ValueError("unknown service: " + service)
    tenant_route = config.get("tenants", {}).get(tenant, {}).get(canonical)
    region_route = None
    if region is not None:
        region_route = config.get("regions", {}).get(region, {}).get(canonical)
    if tenant_route is not None:
        route, selected_by = tenant_route, "tenant"
    elif region_route is not None:
        route, selected_by = region_route, "region"
    else:
        route, selected_by = config["defaults"][canonical], "default"
    return {
        "target": route["target"],
        "timeout_seconds": route["timeout_seconds"],
        "retries": route["retries"],
        "selected_by": selected_by,
    }
