"""Turn a release's bindings plus the artifact catalog into manifest rows."""

ROW_FIELDS = (
    "release_id",
    "version",
    "artifact_id",
    "path",
    "size_bytes",
    "publisher",
    "region",
    "priority",
)
TEXT_FIELDS = ("artifact_id", "path", "publisher", "region")


def _require_text(value, label):
    if not isinstance(value, str) or not value:
        raise ValueError("{} must be a non-empty string, got {!r}".format(label, value))
    return value


def _require_size(artifact):
    size = artifact.get("size_bytes")
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise ValueError(
            "artifact {} has invalid size_bytes: {!r}".format(
                artifact.get("artifact_id"), size
            )
        )
    return size


def find_release(releases, release_id):
    if not isinstance(releases, list):
        raise ValueError("releases payload must be a list")
    for release in releases:
        if not isinstance(release, dict):
            raise ValueError("release entries must be objects")
        if release.get("release_id") == release_id:
            return release
    raise ValueError("unknown release: {}".format(release_id))


def _catalog(artifacts):
    if not isinstance(artifacts, list):
        raise ValueError("artifacts payload must be a list")
    catalog = {}
    for item in artifacts:
        if not isinstance(item, dict) or "artifact_id" not in item:
            raise ValueError("artifact entries must be objects with artifact_id")
        artifact_id = _require_text(item["artifact_id"], "catalog artifact_id")
        if artifact_id in catalog:
            raise ValueError("duplicate artifact_id in catalog: {}".format(artifact_id))
        catalog[artifact_id] = item
    return catalog


def _binding_row(binding, artifact, release):
    """Build one manifest row from an enabled binding."""
    for field in TEXT_FIELDS:
        if field not in artifact:
            raise ValueError(
                "artifact {} missing field: {}".format(artifact.get("artifact_id"), field)
            )
        _require_text(artifact[field], "artifact {} {}".format(artifact["artifact_id"], field))
    row = {
        "release_id": release["release_id"],
        "version": release["version"],
        "artifact_id": artifact["artifact_id"],
        "path": artifact["path"],
        "size_bytes": _require_size(artifact),
        "publisher": artifact["publisher"],
        "region": artifact["region"],
        "priority": binding["priority"],
    }
    # Emit fields in the documented order, which is also the JSONL key order.
    return {field: row[field] for field in ROW_FIELDS}


def build_rows(releases, artifacts, release_id):
    """Select the release's enabled bindings as manifest rows.

    - Eligibility comes from the binding's ``enabled`` flag; catalog ``status``
      is ignored entirely.
    - Rows sort by ascending ``priority``; equal priorities keep binding order.
    - Only the selected release's own bindings are considered.
    """
    release = find_release(releases, release_id)
    for key in ("release_id", "version"):
        if key not in release:
            raise ValueError("release {} missing field: {}".format(release_id, key))
        _require_text(release[key], "release {}".format(key))

    bindings = release.get("bindings")
    if not isinstance(bindings, list):
        raise ValueError("release {} bindings must be a list".format(release_id))

    catalog = _catalog(artifacts)
    rows = []
    for position, binding in enumerate(bindings):
        if not isinstance(binding, dict):
            raise ValueError(
                "release {} binding {} must be an object".format(release_id, position)
            )
        artifact_id = binding.get("artifact_id")
        if not isinstance(artifact_id, str):
            raise ValueError(
                "release {} binding {} has invalid artifact_id: {!r}".format(
                    release_id, position, artifact_id
                )
            )
        if artifact_id not in catalog:
            raise ValueError("unknown artifact: {}".format(artifact_id))
        if not isinstance(binding.get("enabled"), bool):
            raise ValueError(
                "release {} binding {} has non-boolean enabled: {!r}".format(
                    release_id, position, binding.get("enabled")
                )
            )
        priority = binding.get("priority")
        if isinstance(priority, bool) or not isinstance(priority, int):
            raise ValueError(
                "release {} binding {} has non-integer priority: {!r}".format(
                    release_id, position, priority
                )
            )
        if binding["enabled"]:
            rows.append((position, _binding_row(binding, catalog[artifact_id], release)))

    # Stable sort on priority, with binding position as the explicit tiebreaker.
    rows.sort(key=lambda pair: (pair[1]["priority"], pair[0]))
    return [row for _, row in rows]
