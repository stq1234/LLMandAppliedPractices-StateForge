"""Turn a release definition plus an artifact catalog into a manifest."""

from .reports import total_bytes

ARTIFACT_FIELDS = ("artifact_id", "path", "size_bytes", "publisher", "region")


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
        artifact_id = item["artifact_id"]
        if artifact_id in catalog:
            raise ValueError("duplicate artifact_id in catalog: {}".format(artifact_id))
        catalog[artifact_id] = item
    return catalog


def _row(artifact):
    missing = [key for key in ARTIFACT_FIELDS if key not in artifact]
    if missing:
        raise ValueError(
            "artifact {} missing field(s): {}".format(
                artifact.get("artifact_id"), ", ".join(missing)
            )
        )
    size = artifact["size_bytes"]
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise ValueError(
            "artifact {} has invalid size_bytes: {!r}".format(
                artifact["artifact_id"], size
            )
        )
    for key in ("artifact_id", "path", "publisher", "region"):
        value = artifact[key]
        if not isinstance(value, str) or not value:
            raise ValueError(
                "artifact {} has invalid {}: {!r}".format(
                    artifact["artifact_id"], key, value
                )
            )
    return {key: artifact[key] for key in ARTIFACT_FIELDS}


def build_manifest(releases, artifacts, release_id):
    release = find_release(releases, release_id)
    for key in ("release_id", "version"):
        if key not in release:
            raise ValueError("release {} missing field: {}".format(release_id, key))
    artifact_ids = release.get("artifact_ids")
    if not isinstance(artifact_ids, list):
        raise ValueError("release {} artifact_ids must be a list".format(release_id))

    catalog = _catalog(artifacts)
    rows = []
    for artifact_id in artifact_ids:
        if artifact_id not in catalog:
            raise ValueError("unknown artifact: {}".format(artifact_id))
        artifact = catalog[artifact_id]
        if artifact.get("status") == "ready":
            rows.append(_row(artifact))

    return {
        "release_id": release["release_id"],
        "version": release["version"],
        "artifacts": rows,
        "total_bytes": total_bytes(rows),
    }
