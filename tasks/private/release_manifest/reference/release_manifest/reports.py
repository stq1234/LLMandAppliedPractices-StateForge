def publisher_totals(rows):
    totals = {}
    for row in rows:
        publisher = row["publisher"]
        entry = totals.setdefault(publisher, {"artifact_count": 0, "total_bytes": 0})
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
    return {key: totals[key] for key in sorted(totals)}


def rollout_plan(rows):
    plan = {}
    for row in rows:
        region = row["region"]
        entry = plan.setdefault(region, {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []})
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
        entry["artifact_ids"].append(row["artifact_id"])
    return {key: plan[key] for key in sorted(plan)}
