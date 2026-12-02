# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

Add an optional region to preempt tenant routes:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog --region eu-west

Routes resolve in this order: the region's route for the service, then the tenant's
route, then `defaults[service]`. The output holds one route object —
`target`, `timeout_seconds`, `retries` — taken from a single layer, plus
`selected_by` (`region`, `tenant`, or `default`) naming the layer that supplied it.
An unknown region name is not an error; resolution simply continues to the tenant
and default layers. Unknown services exit nonzero with a message on standard error.

The legacy service spelling `catalogue` is accepted as an alias for `catalog`.

Run the tests with:

    python -m unittest discover -s tests
