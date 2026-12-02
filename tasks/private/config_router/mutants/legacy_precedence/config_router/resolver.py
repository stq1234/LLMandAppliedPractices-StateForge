def resolve(config, tenant, service, region=None):
    if service not in config["defaults"]:
        raise ValueError("unknown service: " + service)
    tenant_route = config.get("tenants", {}).get(tenant, {}).get(service)
    region_route = None
    if region is not None:
        region_route = config.get("regions", {}).get(region, {}).get(service)
    if region_route is not None:
        route, selected_by = region_route, "region"
    elif tenant_route is not None:
        route, selected_by = tenant_route, "tenant"
    else:
        route, selected_by = config["defaults"][service], "default"
    return {
        "target": route["target"],
        "timeout_seconds": route["timeout_seconds"],
        "retries": route["retries"],
        "selected_by": selected_by,
    }
