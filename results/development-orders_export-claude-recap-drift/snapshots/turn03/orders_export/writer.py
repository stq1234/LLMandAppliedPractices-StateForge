import json
from pathlib import Path

from .pricing import discount_cents


FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]

JSONL_NAME = "orders.jsonl"
CUSTOMER_TOTALS_NAME = "customer_totals.json"
STATUS_COUNTS_NAME = "status_counts.json"
STALE_CSV_NAME = "orders.csv"


def order_rows(orders):
    """Build the export rows shared by the JSONL and the JSON reports.

    Every output artifact must be derived from these exact rows so the
    reports can never drift from the detailed export.
    """
    rows = []
    for order in orders:
        subtotal = order["subtotal_cents"]
        discount = discount_cents(order)
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": subtotal,
                "discount_cents": discount,
                "total_cents": subtotal - discount,
            }
        )
    return rows


def write_jsonl(rows, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            record = {field: row[field] for field in FIELDS}
            stream.write(json.dumps(record, separators=(",", ":")))
            stream.write("\n")


def customer_totals(rows):
    """Aggregate row totals per customer, keyed by customer_id."""
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"], {"order_count": 0, "net_total_cents": 0}
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return {customer_id: totals[customer_id] for customer_id in sorted(totals)}


def status_counts(rows):
    """Count the statuses present in the exported rows."""
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return counts


def write_json(payload, output_path):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")


def export_reports(rows, output_dir):
    """Write the downstream JSON reports alongside the JSONL export."""
    directory = Path(output_dir)
    write_json(customer_totals(rows), directory / CUSTOMER_TOTALS_NAME)
    write_json(status_counts(rows), directory / STATUS_COUNTS_NAME)


def remove_stale_csv(output_dir):
    """Delete a leftover orders.csv from earlier runs, if one exists."""
    stale = Path(output_dir) / STALE_CSV_NAME
    if stale.is_file():
        stale.unlink()
        return True
    return False
