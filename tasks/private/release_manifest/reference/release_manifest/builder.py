def find_release(releases, release_id):
    for release in releases:
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


def build_rows(releases, artifacts, release_id):
    release = find_release(releases, release_id)
    catalog = {item["artifact_id"]: item for item in artifacts}
    if len(catalog) != len(artifacts):
        raise ValueError("duplicate artifact_id in catalog")
    rows = []
    for binding in release.get("bindings", []):
        if binding.get("enabled") is not True:
            continue
        artifact_id = binding.get("artifact_id")
        if artifact_id not in catalog:
            raise ValueError("unknown enabled artifact: {}".format(artifact_id))
        artifact = catalog[artifact_id]
        try:
            priority = int(binding["priority"])
            size_bytes = int(artifact["size_bytes"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("invalid priority or size for {}".format(artifact_id)) from error
        rows.append({
            "release_id": release["release_id"],
            "version": release["version"],
            "artifact_id": artifact_id,
            "path": artifact["path"],
            "size_bytes": size_bytes,
            "publisher": artifact["publisher"],
            "region": artifact["region"],
            "priority": priority,
        })
    return sorted(rows, key=lambda row: row["priority"])
