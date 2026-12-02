import json
from pathlib import Path


def customer_totals(rows):
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return totals


def status_counts(rows):
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return counts


def write_reports(rows, output_dir):
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    reports = {
        "customer_totals.json": customer_totals(rows),
        "status_counts.json": status_counts(rows),
    }
    for filename, payload in reports.items():
        (path / filename).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
