"""Derive the publisher and rollout summaries from the final manifest rows.

Both helpers take the exact list of rows written to release_manifest.jsonl, so
the summaries cannot describe anything the manifest does not contain.
"""


def total_bytes(rows):
    return sum(row["size_bytes"] for row in rows)


def publisher_totals(rows):
    """Group rows by publisher, keeping first-appearance order."""
    summaries = {}
    for row in rows:
        summary = summaries.setdefault(
            row["publisher"], {"artifact_count": 0, "total_bytes": 0}
        )
        summary["artifact_count"] += 1
        summary["total_bytes"] += row["size_bytes"]
    return summaries


def rollout_plan(rows):
    """Group rows by region, listing artifact_ids in manifest order."""
    plan = {}
    for row in rows:
        region = plan.setdefault(
            row["region"], {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []}
        )
        region["artifact_count"] += 1
        region["total_bytes"] += row["size_bytes"]
        region["artifact_ids"].append(row["artifact_id"])
    return plan
