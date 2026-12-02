import json
from pathlib import Path


def customer_totals(rows):
    """Aggregate order count and net cents per customer from exported rows."""
    totals = {}
    for row in rows:
        customer_id = row["customer_id"]
        bucket = totals.setdefault(
            customer_id, {"order_count": 0, "net_total_cents": 0}
        )
        bucket["order_count"] += 1
        bucket["net_total_cents"] += int(row["total_cents"])
    return {customer_id: totals[customer_id] for customer_id in sorted(totals)}


def status_counts(rows):
    """Count each status present in the exported rows."""
    counts = {}
    for row in rows:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1
    return {status: counts[status] for status in sorted(counts)}


def write_reports(rows, output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    _write_json(directory / "customer_totals.json", customer_totals(rows))
    _write_json(directory / "status_counts.json", status_counts(rows))


def _write_json(path, data):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
