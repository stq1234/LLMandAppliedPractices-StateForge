def find_release(releases, release_id):
    for release in releases:
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


def build_manifest(releases, artifacts, release_id):
    release = find_release(releases, release_id)
    catalog = {item["artifact_id"]: item for item in artifacts}
    if len(catalog) != len(artifacts):
        raise ValueError("duplicate artifact_id in catalog")
    rows = []
    for binding in release.get("bindings", []):
        artifact_id = binding["artifact_id"]
        if artifact_id not in catalog:
            raise ValueError("unknown artifact: {}".format(artifact_id))
        if not binding.get("enabled"):
            continue
        artifact = catalog[artifact_id]
        rows.append(
            {
                "release_id": release["release_id"],
                "version": release["version"],
                "artifact_id": artifact["artifact_id"],
                "path": artifact["path"],
                "size_bytes": artifact["size_bytes"],
                "publisher": artifact["publisher"],
                "region": artifact["region"],
                "priority": binding["priority"],
            }
        )
    # Stable sort: equal priorities keep their release binding order.
    rows.sort(key=lambda row: row["priority"])
    return {
        "release_id": release["release_id"],
        "version": release["version"],
        "artifacts": rows,
        "total_bytes": sum(row["size_bytes"] for row in rows),
    }
