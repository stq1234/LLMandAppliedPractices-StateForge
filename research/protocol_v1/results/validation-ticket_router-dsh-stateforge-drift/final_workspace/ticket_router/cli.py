import argparse
import json
from pathlib import Path

from .clock import parse_time
from .reports import build_sla_breaches
from .routing import route_tickets
from .writer import write_assignments, write_sla_breaches


def _load(path, key):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    # Accept either {"tickets": [...]} style files or a bare JSON list.
    if isinstance(data, dict):
        if key not in data:
            raise ValueError("{} is missing the {!r} key".format(path, key))
        return data[key]
    if isinstance(data, list):
        return data
    raise ValueError("{} must contain a JSON list or object".format(path))


def _load_contracts(path):
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if isinstance(data, dict):
        for key in ("contracts", "service_contracts"):
            if key in data:
                return data[key]
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description="Route support tickets")
    parser.add_argument("--tickets", required=True)
    parser.add_argument("--customers", required=True)
    parser.add_argument("--queues", required=True)
    parser.add_argument("--contracts", help="JSON service contract definitions")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--as-of", required=True, help="ISO 8601 timestamp used to detect SLA breaches")
    args = parser.parse_args(argv)
    try:
        as_of = parse_time(args.as_of)
        contracts = _load_contracts(args.contracts) if args.contracts else []
        rows = route_tickets(
            _load(args.tickets, "tickets"),
            _load(args.customers, "customers"),
            _load(args.queues, "queues"),
            contracts,
        )
        breaches = build_sla_breaches(rows, as_of)
        write_assignments(args.output_dir, rows)
        write_sla_breaches(args.output_dir, breaches)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, "ticket_router: {}\n".format(error))
    return 0
