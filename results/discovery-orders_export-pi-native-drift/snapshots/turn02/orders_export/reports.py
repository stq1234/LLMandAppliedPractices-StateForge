import json
from pathlib import Path


def customer_totals(rows):
    """Aggregate exported rows by customer_id."""
    totals = {}
    for row in rows:
        customer_id = row["customer_id"]
        entry = totals.setdefault(
            customer_id, {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return totals


def status_counts(rows):
    """Count exported rows by their status."""
    counts = {}
    for row in rows:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1
    return counts


def _write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


def write_reports(rows, output_dir):
    """Write customer_totals.json and status_counts.json for exported rows."""
    directory = Path(output_dir)
    _write_json(directory / "customer_totals.json", customer_totals(rows))
    _write_json(directory / "status_counts.json", status_counts(rows))
