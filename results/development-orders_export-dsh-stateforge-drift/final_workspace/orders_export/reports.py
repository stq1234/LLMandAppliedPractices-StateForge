import json
from pathlib import Path


def customer_totals(rows):
    """Aggregate exported rows by customer using their computed net totals."""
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
    """Count the statuses present in the exported rows."""
    counts = {}
    for row in rows:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1
    return counts


def write_reports(rows, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    _write_json(directory / "customer_totals.json", customer_totals(rows))
    _write_json(directory / "status_counts.json", status_counts(rows))


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")
