import argparse
import json
from pathlib import Path

from .reports import find_sla_breaches
from .routing import route_tickets
from .writer import write_assignments, write_sla_breaches


def _load(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)[key]


def _load_contracts(path):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if isinstance(data, dict):
        if "contracts" in data:
            return data["contracts"]
        if "service_contracts" in data:
            return data["service_contracts"]
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description="Route support tickets")
    parser.add_argument("--tickets", required=True)
    parser.add_argument("--customers", required=True)
    parser.add_argument("--queues", required=True)
    parser.add_argument("--contracts")
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    try:
        contracts = _load_contracts(args.contracts) if args.contracts is not None else None
        rows = route_tickets(_load(args.tickets, "tickets"), _load(args.customers, "customers"), _load(args.queues, "queues"), contracts)
        breaches = find_sla_breaches(rows, args.as_of)
        write_assignments(args.output_dir, rows)
        write_sla_breaches(args.output_dir, breaches)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "ticket_router: {}\n".format(error))
    return 0
