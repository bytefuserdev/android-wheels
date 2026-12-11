from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from android_wheels.metadata import read_json, write_json
from android_wheels.pypi import SourceRelease, download_verified, fetch_json, get_latest_release, newest_stable_sdist
from android_wheels.inspection import inspect_sdist
from android_wheels.recipes import load_recipe


def discover_configured_releases(root: str | Path, settings: dict, fetcher=fetch_json) -> dict:
    root = Path(root)
    recipes = sorted((root / "recipes").glob("*.yaml"))
    old = read_json(root / "metadata/releases.json", {"packages": {}, "history": []})
    state = old.setdefault("packages", {})
    changes = []
    errors = []
    initial_security_event_count = len(old.get("security_events", []))
    for recipe_path in recipes:
        try:
            recipe = load_recipe(recipe_path)
            if recipe.review_status != "reviewed":
                continue
            release = get_latest_release(recipe.name, settings["pypi_json_url"], recipe.version_constraint, fetcher)
        except Exception as exc:
            errors.append({"recipe": recipe_path.name, "error": str(exc)})
            continue
        key = recipe.archive_name.lower()
        existing = state.get(key, {})
        versions = existing.setdefault("versions", {})
        if release.version in versions and versions[release.version].get("source_sha256") != release.sha256:
            message = f"PyPI source digest changed for already recorded {key} {release.version}; manual review required"
            errors.append({"recipe": recipe_path.name, "error": message})
            old.setdefault("security_events", []).append({"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "package": key, "version": release.version, "event": "source_digest_changed",
                "recorded_sha256": versions[release.version].get("source_sha256"), "observed_sha256": release.sha256})
            continue
        if release.version not in versions:
            with TemporaryDirectory(prefix="android-wheels-inspect-") as temp_dir:
                source_path = download_verified(release, Path(temp_dir) / release.filename)
                source_inspection = inspect_sdist(str(source_path))
            versions[release.version] = {
                "pypi_name": release.package,
                "version": release.version,
                "source_url": release.url,
                "source_filename": release.filename,
                "source_sha256": release.sha256,
                "upload_time": release.upload_time,
                "status": "discovered",
                "discovered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "recipe": str(recipe_path),
                "source_inspection": source_inspection,
            }
            changes.append({"package": key, "version": release.version, "source_sha256": release.sha256})
        existing["latest_stable_version"] = release.version
        existing["latest_checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        state[key] = existing
    if changes or len(old.get("security_events", [])) > initial_security_event_count:
        old["history"].append({"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "new_releases": changes, "errors": errors})
        write_json(root / "metadata/releases.json", old)
    if errors and not state:
        raise RuntimeError("all package discovery requests failed")
    return {"new_releases": changes, "errors": errors, "package_count": len(state)}


def release_for_version(package: str, version: str, endpoint: str, fetcher=fetch_json) -> SourceRelease:
    package_url = endpoint.format(package=package)
    version_url = package_url.rsplit("/json", 1)[0] + f"/{version}/json"
    data = fetcher(version_url)
    release_files = data.get("urls", [])
    info = {"releases": {version: release_files}}
    return newest_stable_sdist(package, info)
