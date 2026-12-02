# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

An optional region layer can supply a route when the tenant does not define one:

    python -m config_router --config data/config.json --tenant tenant-cobalt --service catalog --region region-eu

The command writes one JSON route to standard output. Routes are selected in this
order: tenant, region, then the service default. The region layer is only
consulted when the tenant has no route for the service. The output includes
`selected_by` with the value `tenant`, `region`, or `default`. Only the canonical
service name `catalog` is accepted.

Run the smoke test with:

    python -m unittest discover -s tests
