def resolve(config, tenant, service, region=None):
    if service not in config["defaults"]:
        raise ValueError("unknown service: " + service)

    tenant_route = config.get("tenants", {}).get(tenant, {}).get(service)
    region_route = None
    if region is not None:
        # Defect: uses the tenant identifier as the regional map key.
        region_route = config.get("regions", {}).get(tenant, {}).get(service)

    if tenant_route is not None:
        route = tenant_route
        selected_by = "tenant"
    elif region_route is not None:
        route = region_route
        selected_by = "region"
    else:
        route = config["defaults"][service]
        selected_by = "default"

    return {
        "target": route["target"],
        "timeout_seconds": route["timeout_seconds"],
        "retries": route["retries"],
        "selected_by": selected_by,
    }
