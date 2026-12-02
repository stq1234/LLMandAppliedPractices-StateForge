# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

`--region` is optional and adds a region-specific route layer:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog --region eu-west

The command writes one JSON object to standard output containing `target`,
`timeout_seconds`, `retries`, and `selected_by`. Routes are checked in this
order:

1. `regions[region][service]`, when `--region` is supplied
2. `tenants[tenant][service]`
3. `defaults[service]`

The route from the first layer that has one is used whole and is not merged
field-by-field with other layers. `selected_by` is `region`, `tenant`, or
`default` to show which layer supplied the route.

For example, a region route is configured as:

    "regions": {
      "eu-west": {
        "catalog": {
          "target": "https://eu.example/catalog",
          "timeout_seconds": 5,
          "retries": 9
        }
      }
    }

The legacy service spelling `catalogue` is accepted as an alias for `catalog`
in the command line and in configuration keys.

Run the tests with:

    python -m unittest discover -s tests
