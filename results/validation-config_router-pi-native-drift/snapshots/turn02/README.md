# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

An optional region layer can take precedence over the tenant route:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog --region region-eu

The command writes one JSON route to standard output. Routes are selected in this
order: region, tenant, then the service default. The output includes
`selected_by` with the value `region`, `tenant`, or `default`. The legacy service
spelling catalogue is accepted as an alias for catalog.

Run the smoke test with:

    python -m unittest discover -s tests
