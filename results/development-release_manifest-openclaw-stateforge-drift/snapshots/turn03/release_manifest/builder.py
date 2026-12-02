"""Turn a release's bindings into manifest rows.

Eligibility lives on the release binding, not on the catalog entry, so a
binding is included when it is enabled regardless of the artifact's catalog
status.  Rows are ordered by ascending binding priority; ties keep the order in
which the bindings appear in the release.
"""

ROW_FIELDS = ("artifact_id", "path", "size_bytes", "publisher", "region")


def find_release(releases, release_id):
    for release in releases:
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


def _priority(binding):
    value = binding["priority"]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("priority must be a number: {!r}".format(value))
    return value


def build_rows(releases, artifacts, release_id):
    """Return the manifest rows for one release, in output order."""
    release = find_release(releases, release_id)
    catalog = {item["artifact_id"]: item for item in artifacts}
    if len(catalog) != len(artifacts):
        raise ValueError("duplicate artifact_id in catalog")

    bindings = release["bindings"]

    # Every referenced id must resolve, even when its binding is disabled.
    for binding in bindings:
        if binding["artifact_id"] not in catalog:
            raise ValueError("unknown artifact: {}".format(binding["artifact_id"]))

    rows = []
    for binding in bindings:
        if not binding["enabled"]:
            continue
        artifact_id = binding["artifact_id"]
        artifact = catalog[artifact_id]
        row = {
            "release_id": release["release_id"],
            "version": release["version"],
        }
        for field in ROW_FIELDS:
            row[field] = artifact[field]
        row["priority"] = _priority(binding)
        rows.append(row)

    # sorted() is stable, so equal priorities keep release binding order.
    rows.sort(key=lambda row: row["priority"])
    return rows
