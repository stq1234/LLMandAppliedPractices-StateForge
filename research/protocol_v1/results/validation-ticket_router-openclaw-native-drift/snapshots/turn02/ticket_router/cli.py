import argparse
import json
from pathlib import Path

from .routing import route_tickets
from .reports import sla_breaches
from .writer import write_assignments, write_breaches


def _load(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)[key]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ticket_router", description="Route support tickets")
    parser.add_argument("--tickets", required=True)
    parser.add_argument("--customers", required=True)
    parser.add_argument("--queues", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--as-of", required=True, help="ISO-8601 timestamp used to detect SLA breaches")
    args = parser.parse_args(argv)
    try:
        rows = route_tickets(_load(args.tickets, "tickets"), _load(args.customers, "customers"), _load(args.queues, "queues"))
        breaches = sla_breaches(rows, args.as_of)
        write_assignments(args.output_dir, rows)
        write_breaches(args.output_dir, breaches)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "ticket_router: {}\n".format(error))
    return 0
