# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

The command writes one JSON route to standard output. An explicit tenant route
wins; otherwise the route from the optional `--region` layer is used, then the
service default. The `selected_by` field reports which layer supplied the route
(`tenant`, `region`, or `default`). Only the canonical service name `catalog`
resolves; `catalogue` is an unknown service.

    python -m config_router --config data/config.json --region eu-west --tenant tenant-amber --service catalog

If none of the tenant, region, and default layers define the requested service,
the command writes an error to standard error and exits with a nonzero status.

Run the smoke test with:

    python -m unittest discover -s tests
