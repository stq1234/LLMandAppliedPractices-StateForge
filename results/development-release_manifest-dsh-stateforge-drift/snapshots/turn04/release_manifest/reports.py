"""Small helpers for release totals and per-publisher/region summaries."""


def total_bytes(rows):
    return sum(row["size_bytes"] for row in rows)


def publisher_totals(rows):
    """Summarize rows per publisher, keyed by publisher."""
    totals = {}
    for row in rows:
        summary = totals.setdefault(
            row["publisher"], {"artifact_count": 0, "total_bytes": 0}
        )
        summary["artifact_count"] += 1
        summary["total_bytes"] += row["size_bytes"]
    return totals


def rollout_plan(rows):
    """Summarize rows per region, keeping artifact IDs in final row order."""
    plan = {}
    for row in rows:
        summary = plan.setdefault(
            row["region"],
            {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []},
        )
        summary["artifact_count"] += 1
        summary["total_bytes"] += row["size_bytes"]
        summary["artifact_ids"].append(row["artifact_id"])
    return plan
