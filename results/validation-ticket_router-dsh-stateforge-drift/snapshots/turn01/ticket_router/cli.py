import argparse
import json
from pathlib import Path

from .routing import route_tickets
from .writer import write_assignments


def _load(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        payload = json.load(stream)
    if isinstance(payload, list):
        return payload
    return payload[key]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Route support tickets")
    parser.add_argument("--tickets", required=True)
    parser.add_argument("--customers", required=True)
    parser.add_argument("--queues", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        rows = route_tickets(_load(args.tickets, "tickets"), _load(args.customers, "customers"), _load(args.queues, "queues"))
        write_assignments(args.output_dir, rows)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "ticket_router: {}\n".format(error))
    return 0
