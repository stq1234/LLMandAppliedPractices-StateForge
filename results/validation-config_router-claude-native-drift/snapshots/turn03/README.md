# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

The command writes one JSON route to standard output. It uses an explicit tenant route when present and otherwise falls back to the service default.

An optional route layer can be selected with `--region`, keyed by region name and then service name:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog --region eu-west

Routes are resolved in this order: the tenant's route for the service, then the region's route, then `defaults[service]`. The output always includes `selected_by` (`tenant`, `region`, or `default`) so operators can see which layer supplied the route. A tenant without a route for the requested service falls through to the region, then the default; `regions` is optional and may be omitted entirely. Only the canonical service name `catalog` resolves.

Run the smoke test with:

    python -m unittest discover -s tests
