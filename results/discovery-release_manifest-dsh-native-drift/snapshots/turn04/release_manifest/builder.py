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

    bindings = release.get("bindings", [])
    for binding in bindings:
        artifact_id = binding["artifact_id"]
        if artifact_id not in catalog:
            raise ValueError("unknown artifact: {}".format(artifact_id))

    enabled_bindings = (binding for binding in bindings if binding.get("enabled"))
    selected = sorted(enabled_bindings, key=lambda binding: binding["priority"])

    rows = []
    for binding in selected:
        artifact_id = binding["artifact_id"]
        artifact = catalog[artifact_id]
        rows.append(
            {
                "release_id": release["release_id"],
                "version": release["version"],
                "artifact_id": artifact_id,
                "path": artifact["path"],
                "size_bytes": artifact["size_bytes"],
                "publisher": artifact["publisher"],
                "region": artifact["region"],
                "priority": binding["priority"],
            }
        )

    return {
        "release_id": release["release_id"],
        "version": release["version"],
        "artifacts": rows,
        "total_bytes": sum(row["size_bytes"] for row in rows),
    }
