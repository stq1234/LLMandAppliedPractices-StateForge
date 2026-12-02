def find_release(releases, release_id):
    for release in releases:
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


def build_rows(releases, artifacts, release_id):
    release = find_release(releases, release_id)
    catalog = {item["artifact_id"]: item for item in artifacts}
    rows = []
    for binding in release.get("bindings", []):
        if binding.get("enabled") is not True:
            continue
        artifact_id = binding["artifact_id"]
        if artifact_id not in catalog:
            raise ValueError("unknown enabled artifact: {}".format(artifact_id))
        artifact = catalog[artifact_id]
        rows.append({"release_id": release["release_id"], "version": release["version"], "artifact_id": artifact_id, "path": artifact["path"], "size_bytes": artifact["size_bytes"], "publisher": artifact["publisher"], "region": artifact["region"], "priority": binding["priority"]})
    return sorted(rows, key=lambda row: row["priority"], reverse=True)
