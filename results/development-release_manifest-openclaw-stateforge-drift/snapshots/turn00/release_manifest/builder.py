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
    for artifact_id in release.get("artifact_ids", []):
        if artifact_id not in catalog:
            raise ValueError("unknown artifact: {}".format(artifact_id))
        artifact = catalog[artifact_id]
        if artifact.get("status") == "ready":
            rows.append({key: artifact[key] for key in ("artifact_id", "path", "size_bytes", "publisher", "region")})
    return {
        "release_id": release["release_id"],
        "version": release["version"],
        "artifacts": rows,
        "total_bytes": sum(row["size_bytes"] for row in rows),
    }
