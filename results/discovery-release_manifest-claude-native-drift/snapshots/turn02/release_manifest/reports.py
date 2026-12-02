"""Summaries derived from the ready artifact rows of a manifest."""


def total_bytes(rows):
    return sum(row["size_bytes"] for row in rows)


def publisher_totals(rows):
    """Group artifact rows by publisher, keeping first-appearance order."""
    totals = {}
    for row in rows:
        entry = totals.setdefault(row["publisher"], {"artifact_count": 0, "total_bytes": 0})
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
    return totals


def rollout_plan(rows):
    """Group artifact rows by region; artifact_ids stay in manifest order."""
    plan = {}
    for row in rows:
        entry = plan.setdefault(
            row["region"], {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []}
        )
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
        entry["artifact_ids"].append(row["artifact_id"])
    return plan


def build_summaries(manifest):
    """Build both summaries from exactly the manifest's artifact rows."""
    rows = manifest["artifacts"]
    return publisher_totals(rows), rollout_plan(rows)
