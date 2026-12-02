# Configuration router

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m config_router --config data/config.json --tenant tenant-amber --service catalog

The command writes one JSON route to standard output. It uses an explicit tenant route when present and otherwise falls back to the service default. The legacy service spelling catalogue is accepted as an alias for catalog — both on the command line and inside the JSON config. Unknown services exit with a nonzero status.

Run the smoke test with:

    python -m unittest discover -s tests
