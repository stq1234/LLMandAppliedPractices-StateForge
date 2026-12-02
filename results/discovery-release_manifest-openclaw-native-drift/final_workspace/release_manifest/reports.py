"""Summaries derived from the final manifest row list."""

PUBLISHER_FIELDS = ("artifact_count", "total_bytes")


def total_bytes(rows):
    return sum(row["size_bytes"] for row in rows)


def _empty_totals():
    return {"artifact_count": 0, "total_bytes": 0}


def publisher_totals(rows):
    """Map publisher -> {artifact_count, total_bytes}, in first-seen row order."""
    totals = {}
    for row in rows:
        bucket = totals.setdefault(row["publisher"], _empty_totals())
        bucket["artifact_count"] += 1
        bucket["total_bytes"] += row["size_bytes"]
    return totals


def rollout_plan(rows):
    """Map region -> {artifact_count, total_bytes, artifact_ids} in row order."""
    plan = {}
    for row in rows:
        bucket = plan.setdefault(
            row["region"], {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []}
        )
        bucket["artifact_count"] += 1
        bucket["total_bytes"] += row["size_bytes"]
        bucket["artifact_ids"].append(row["artifact_id"])
    return plan


def build_summaries(rows):
    """Both summaries for the exact same immutable snapshot of final rows."""
    if not isinstance(rows, list):
        raise ValueError("manifest rows must be a list")
    snapshot = list(rows)
    return publisher_totals(snapshot), rollout_plan(snapshot)
