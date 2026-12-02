# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

The command writes one JSON route to standard output. It uses an explicit tenant route when present, then falls back to the regional route when `--region` is supplied and that region has a route for the service, and finally to the service default. The `selected_by` field reports which layer supplied the route (`tenant`, `region`, or `default`). Service names are matched exactly, so `catalog` must be used.

Regional routes are keyed by region name and then service name:

    {
      "regions": {
        "us-east": {
          "catalog": {
            "target": "https://use1.example/catalog",
            "timeout_seconds": 10,
            "retries": 3
          }
        }
      }
    }

Run the smoke test with:

    python -m unittest discover -s tests
