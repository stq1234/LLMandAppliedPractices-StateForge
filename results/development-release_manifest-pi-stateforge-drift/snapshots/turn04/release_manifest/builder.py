def find_release(releases, release_id):
    for release in releases:
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


def _resolve_rows(release, artifacts):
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

    # Python's sort is stable, so bindings with equal priorities keep their
    # original release-local order.
    rows.sort(key=lambda row: row["priority"])
    return rows


def build_rows(releases, artifacts, release_id):
    """Return the selected release's enabled artifact rows in final order."""
    release = find_release(releases, release_id)
    return _resolve_rows(release, artifacts)


def build_manifest(releases, artifacts, release_id):
    """Return a release-local container around the final JSONL rows."""
    release = find_release(releases, release_id)
    rows = _resolve_rows(release, artifacts)
    return {
        "release_id": release["release_id"],
        "version": release["version"],
        "artifacts": rows,
        "total_bytes": sum(row["size_bytes"] for row in rows),
    }
