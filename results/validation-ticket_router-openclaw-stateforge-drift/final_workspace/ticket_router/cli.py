import argparse
import json
from pathlib import Path

from .clock import parse_time
from .routing import find_sla_breaches, route_tickets
from .writer import write_assignments, write_sla_breaches


def _load(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)[key]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ticket_router", description="Route support tickets")
    parser.add_argument("--tickets", required=True)
    parser.add_argument("--customers", required=True)
    parser.add_argument("--queues", required=True)
    parser.add_argument("--contracts", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--as-of", required=True)
    args = parser.parse_args(argv)
    try:
        cutoff = parse_time(args.as_of)
        rows = route_tickets(
            _load(args.tickets, "tickets"),
            _load(args.customers, "customers"),
            _load(args.queues, "queues"),
            _load(args.contracts, "contracts"),
        )
        breaches = find_sla_breaches(rows, cutoff)
        write_assignments(args.output_dir, rows)
        write_sla_breaches(args.output_dir, breaches)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "ticket_router: {}\n".format(error))
    return 0
