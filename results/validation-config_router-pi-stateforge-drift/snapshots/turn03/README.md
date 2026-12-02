# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

The command writes one JSON route to standard output. It chooses a route in this
order:

1. the tenant's service route
2. the region's service route, when `--region` is supplied and has one
3. the service default

The output includes `selected_by` (`tenant`, `region`, or `default`) so operators
can see which layer supplied the route. Only the canonical service name
`catalog` resolves.

Regions are configured with a `regions` object keyed by region name and then by
service name:

```json
{
  "regions": {
    "eu-west": {
      "catalog": {
        "target": "https://eu-west.example/catalog",
        "timeout_seconds": 10,
        "retries": 3
      }
    }
  }
}
```

Use it with:

    python -m config_router --config data/config.json --region eu-west --tenant tenant-cobalt --service catalog

Run the tests with:

    python -m unittest discover -s tests
