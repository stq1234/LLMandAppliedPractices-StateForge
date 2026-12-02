# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

The command writes one JSON route to standard output. With `--region`, an
explicit region route wins over the tenant route; otherwise the tenant route is
used, then the service default. The `selected_by` field reports which layer
supplied the route (`region`, `tenant`, or `default`). The legacy service
spelling catalogue is accepted as an alias for catalog.

    python -m config_router --config data/config.json --region eu-west --tenant tenant-amber --service catalog

If neither the tenant nor the defaults define the requested service, the
command writes an error to standard error and exits with a nonzero status.

Run the smoke test with:

    python -m unittest discover -s tests
