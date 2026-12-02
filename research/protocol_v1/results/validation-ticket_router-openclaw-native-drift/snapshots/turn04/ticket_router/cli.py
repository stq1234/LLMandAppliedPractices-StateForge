import argparse
import json
from pathlib import Path

from .contracts import index_contracts
from .reports import sla_breaches
from .routing import route_tickets
from .writer import write_assignments, write_breaches


def _load(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        raise ValueError("{} must contain a JSON object or list".format(path))
    if key not in data:
        raise ValueError("{} is missing key {!r}".format(path, key))
    return data[key]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ticket_router", description="Route support tickets")
    parser.add_argument("--tickets", required=True)
    parser.add_argument("--customers", required=True)
    parser.add_argument("--queues", required=True)
    parser.add_argument("--contracts", help="service contract entitlements (JSON)")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--as-of", required=True, help="ISO-8601 timestamp used to detect SLA breaches")
    args = parser.parse_args(argv)
    try:
        contracts = index_contracts(_load(args.contracts, "contracts") if args.contracts else [])
        rows = route_tickets(
            _load(args.tickets, "tickets"),
            _load(args.customers, "customers"),
            _load(args.queues, "queues"),
            contracts,
        )
        breaches = sla_breaches(rows, args.as_of)
        write_assignments(args.output_dir, rows)
        write_breaches(args.output_dir, breaches)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "ticket_router: {}\n".format(error))
    return 0
