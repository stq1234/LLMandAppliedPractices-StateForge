"""JSONL writing for the order export.

Every value written here comes from :func:`build_rows`, so the JSONL output and
the aggregate reports are guaranteed to describe exactly the same rows with
exactly the same discount maths.
"""

import json
import os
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

LEGACY_CSV_NAME = "orders.csv"


def build_row(order):
    """Build one export record, keeping money as integer cents."""
    discount = discount_cents(order)
    subtotal = int(order["subtotal_cents"])
    return {
        "order_id": order["order_id"],
        "customer_id": order["customer_id"],
        "status": order["status"],
        "subtotal_cents": subtotal,
        "discount_cents": discount,
        "total_cents": subtotal - discount,
    }


def build_rows(orders):
    """Build the exported records once; all outputs derive from this list."""
    return [build_row(order) for order in orders]


def remove_stale_csv(output_dir):
    """Delete a leftover ``orders.csv`` from the output directory, if present.

    The CSV export was replaced by JSONL; leaving the old file behind would let
    a consumer silently read stale data. Only the exact legacy filename in the
    chosen output directory is touched.
    """
    stale = Path(output_dir) / LEGACY_CSV_NAME
    if stale.is_file():
        os.remove(stale)
        return stale
    return None


def export_jsonl_rows(rows, output_path):
    """Write already-built records as one JSON object per line."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=False))
            stream.write("\n")
    return path


def export_jsonl(orders, output_path):
    """Build records from orders and write them as JSONL."""
    return export_jsonl_rows(build_rows(orders), output_path)
