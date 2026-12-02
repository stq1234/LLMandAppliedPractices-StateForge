"""Small helpers for release totals and rollout summaries."""


def total_bytes(rows):
    return sum(row["size_bytes"] for row in rows)


def publisher_totals(rows):
    """Aggregate manifest rows by publisher, preserving first-seen order."""
    totals = {}
    for row in rows:
        publisher = row["publisher"]
        summary = totals.setdefault(
            publisher, {"artifact_count": 0, "total_bytes": 0}
        )
        summary["artifact_count"] += 1
        summary["total_bytes"] += row["size_bytes"]
    return totals


def rollout_plan(rows):
    """Aggregate manifest rows by region, preserving manifest row order."""
    plan = {}
    for row in rows:
        region = row["region"]
        summary = plan.setdefault(
            region,
            {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []},
        )
        summary["artifact_count"] += 1
        summary["total_bytes"] += row["size_bytes"]
        summary["artifact_ids"].append(row["artifact_id"])
    return plan
