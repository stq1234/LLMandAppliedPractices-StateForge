# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

Add an optional region to supply routes the tenant does not override:

    python -m config_router --config data/config.json --tenant tenant-amber --service billing --region us-east

Routes resolve in this order: the tenant's explicit route for the service, then
the region's route, then `defaults[service]`. The output holds one route object —
`target`, `timeout_seconds`, `retries` — taken whole from a single layer, plus
`selected_by` (`tenant`, `region`, or `default`) naming the layer that supplied it.
An unknown region name is not an error; resolution simply continues to the default
layer. Unknown services exit nonzero with a message on standard error.

Only the canonical service name `catalog` resolves. The legacy spelling
`catalogue` is treated as an unknown service.

Run the tests with:

    python -m unittest discover -s tests
