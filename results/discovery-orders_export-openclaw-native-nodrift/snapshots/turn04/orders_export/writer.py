"""Build export rows once, then derive every output from those same rows."""

import json
import os
from pathlib import Path

from .pricing import discount_cents, total_cents


FIELDS = (
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
)


def build_rows(orders):
    """Normalize sorted orders into export rows; the single source of truth."""
    rows = []
    for order in orders:
        rows.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "status": order["status"],
                "subtotal_cents": int(order["subtotal_cents"]),
                "discount_cents": discount_cents(order),
                "total_cents": total_cents(order),
            }
        )
    return rows


def customer_totals(rows):
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["customer_id"],
            {"order_count": 0, "net_total_cents": 0},
        )
        entry["order_count"] += 1
        entry["net_total_cents"] += row["total_cents"]
    return {key: totals[key] for key in sorted(totals)}


def status_counts(rows):
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {key: counts[key] for key in sorted(counts)}


def _write_json(path, payload):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, sort_keys=False)
        stream.write("\n")


def write_exports(rows, output_dir):
    """Write orders.jsonl, customer_totals.json, and status_counts.json."""
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)

    with (path / "orders.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps({name: row[name] for name in FIELDS}))
            stream.write("\n")

    _write_json(path / "customer_totals.json", customer_totals(rows))
    _write_json(path / "status_counts.json", status_counts(rows))

    # The previous contract produced a CSV; drop it so only one format exists.
    stale = path / "orders.csv"
    if stale.exists():
        os.remove(stale)

    return path
