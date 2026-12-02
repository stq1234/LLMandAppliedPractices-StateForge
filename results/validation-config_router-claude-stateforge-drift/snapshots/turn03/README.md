# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

Add `--region eu-west` to consult the optional region layer. Routes are chosen from the highest matching layer: an explicit tenant route, then a region route, then the service default. The output also carries `selected_by` (`tenant`, `region`, or `default`) so operators can see which layer supplied the route.

The command writes one JSON route to standard output. Only the canonical service name `catalog` is recognized; there is no legacy alias. Unknown services exit with a nonzero status.

Region routes live under a `regions` map keyed by region name and then service name:

    {
      "regions": {
        "eu-west": {
          "catalog": {
            "target": "https://eu-west.example/catalog",
            "timeout_seconds": 8,
            "retries": 2
          }
        }
      }
    }

A route is always reported as a single unit with its `target`, `timeout_seconds`, and `retries` taken from the same layer — fields are never mixed across layers.

Run the smoke test with:

    python -m unittest discover -s tests
