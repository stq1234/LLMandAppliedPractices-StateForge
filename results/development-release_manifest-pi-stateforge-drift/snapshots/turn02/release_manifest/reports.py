"""Small helpers for release totals and summaries."""


def total_bytes(rows):
    return sum(row["size_bytes"] for row in rows)


def publisher_totals(rows):
    """Group ready artifact rows by publisher, preserving manifest order."""
    totals = {}
    for row in rows:
        entry = totals.setdefault(
            row["publisher"],
            {"artifact_count": 0, "total_bytes": 0},
        )
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
    return totals


def rollout_plan(rows):
    """Group ready artifact rows by region, preserving manifest order."""
    plan = {}
    for row in rows:
        entry = plan.setdefault(
            row["region"],
            {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []},
        )
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
        entry["artifact_ids"].append(row["artifact_id"])
    return plan
