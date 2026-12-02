"""Aggregate reports derived from the exported JSONL rows.

Both reports take the row list produced by :func:`orders_export.writer.build_rows`
and therefore reuse the exact same selection, ordering and discount maths as
``orders.jsonl``. Money stays integer cents throughout.
"""

import json
from pathlib import Path


def customer_totals(rows):
    """Aggregate rows into ``{customer_id: {order_count, net_total_cents}}``.

    Key order is sorted by customer id so repeated runs are byte-identical.
    """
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
    """Count exported rows per status, including only statuses actually present."""
    counts = {}
    for row in rows:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1
    return {status: counts[status] for status in sorted(counts)}


def write_json(payload, output_path):
    """Write ``payload`` as pretty-printed UTF-8 JSON, creating directories."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, ensure_ascii=False, sort_keys=False)
        stream.write("\n")
    return path


def export_reports(rows, output_dir):
    """Write both aggregate reports into ``output_dir``; return their paths."""
    directory = Path(output_dir)
    totals_path = write_json(customer_totals(rows), directory / "customer_totals.json")
    counts_path = write_json(status_counts(rows), directory / "status_counts.json")
    return totals_path, counts_path
