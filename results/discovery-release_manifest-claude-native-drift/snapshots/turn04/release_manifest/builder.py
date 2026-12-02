def find_release(releases, release_id):
    for release in releases:
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


ARTIFACT_FIELDS = ("artifact_id", "path", "size_bytes", "publisher", "region")


def build_manifest(releases, artifacts, release_id):
    release = find_release(releases, release_id)
    catalog = {item["artifact_id"]: item for item in artifacts}
    if len(catalog) != len(artifacts):
        raise ValueError("duplicate artifact_id in catalog")

    bindings = release.get("bindings", [])
    for binding in bindings:
        if binding["artifact_id"] not in catalog:
            raise ValueError("unknown artifact: {}".format(binding["artifact_id"]))

    # Eligibility is per binding: enabled only, regardless of catalog status.
    # Stable sort keeps binding order for equal priorities.
    enabled = [
        (index, binding)
        for index, binding in enumerate(bindings)
        if binding.get("enabled")
    ]
    enabled.sort(key=lambda pair: (pair[1]["priority"], pair[0]))

    rows = []
    for _, binding in enabled:
        artifact = catalog[binding["artifact_id"]]
        row = {"release_id": release["release_id"], "version": release["version"]}
        for key in ARTIFACT_FIELDS:
            row[key] = artifact[key]
        row["priority"] = binding["priority"]
        rows.append(row)

    return {
        "release_id": release["release_id"],
        "version": release["version"],
        "artifacts": rows,
        "total_bytes": sum(row["size_bytes"] for row in rows),
    }
