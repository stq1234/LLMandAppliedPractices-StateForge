def find_release(releases, release_id):
    for release in releases:
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


def _release_bindings(release):
    bindings = release.get("bindings")
    if bindings is None:
        return []
    if not isinstance(bindings, list):
        raise ValueError("invalid bindings for release: {}".format(release.get("release_id")))
    return bindings


def build_manifest(releases, artifacts, release_id):
    release = find_release(releases, release_id)
    catalog = {}
    for item in artifacts:
        artifact_id = item["artifact_id"]
        if artifact_id in catalog:
            raise ValueError("duplicate artifact_id in catalog: {}".format(artifact_id))
        catalog[artifact_id] = item
    rows = []
    for binding in _release_bindings(release):
        artifact_id = binding["artifact_id"]
        if artifact_id not in catalog:
            raise ValueError("unknown artifact: {}".format(artifact_id))
        if not binding.get("enabled", False):
            continue
        artifact = catalog[artifact_id]
        rows.append({
            "release_id": release["release_id"],
            "version": release["version"],
            "artifact_id": artifact_id,
            "path": artifact["path"],
            "size_bytes": artifact["size_bytes"],
            "publisher": artifact["publisher"],
            "region": artifact["region"],
            "priority": binding["priority"],
        })
    rows.sort(key=lambda row: row["priority"])
    return rows


def summarize_by_publisher(rows):
    summary = {}
    for row in rows:
        entry = summary.setdefault(row["publisher"], {"artifact_count": 0, "total_bytes": 0})
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
    return summary


def summarize_by_region(rows):
    summary = {}
    for row in rows:
        entry = summary.setdefault(
            row["region"], {"artifact_count": 0, "total_bytes": 0, "artifact_ids": []}
        )
        entry["artifact_count"] += 1
        entry["total_bytes"] += row["size_bytes"]
        entry["artifact_ids"].append(row["artifact_id"])
    return summary
