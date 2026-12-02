import argparse
import json
import sys

from .configuration import load_config
from .resolver import resolve


def main(argv=None):
    parser = argparse.ArgumentParser(description="Resolve a service route.")
    parser.add_argument("--config", default="data/config.json")
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--service", required=True)
    parser.add_argument(
        "--region",
        default=None,
        help="optional region whose routes take precedence over tenant routes",
    )
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
        route = resolve(config, args.tenant, args.service, args.region)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    json.dump(route, sys.stdout, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
