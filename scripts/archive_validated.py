from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from android_wheels.config import load_yaml
from android_wheels.architectures import architectures_from_mapping
from android_wheels.matrix import generate_matrix, load_python_support
from android_wheels.recipes import load_recipe
from android_wheels.index import generate_simple_index
from android_wheels.metadata import read_json, write_json
from android_wheels.metadata_indexes import refresh_global_indexes
from android_wheels.storage.archive import append_archive, append_external_record, append_failure_attempt, github_release_upload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validated-dir", required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    validated = Path(args.validated_dir)
    storage = load_yaml(root / "config/storage.yaml")
    records = sorted(validated.glob("**/*.whl.json"))
    failures = sorted((validated / "failure-records").glob("*.json"))
    archived = []
    for record_path in records:
        record = read_json(record_path)
        wheel = record_path.parent / record["wheel"]["filename"]
        package, version = record["package"], record["version"]
        if storage.get("backend", "git") == "git":
            path = append_archive(wheel, package, version, record, root,
                int(storage["large_file_warning_bytes"]), int(storage["git_file_hard_limit_bytes"]))
            archived.append(str(path))
        elif storage.get("backend") == "github-releases":
            existing_metadata = read_json(root / "packages" / package / version / "build-metadata.json", {"build_attempts": []})
            existing = next((item for item in existing_metadata.get("build_attempts", []) if item.get("build_id") == record.get("build_id")), None)
            if existing and existing.get("status") == "validated" and existing.get("wheel", {}).get("sha256") == record.get("wheel", {}).get("sha256") and existing.get("wheel", {}).get("uri"):
                uri = existing["wheel"]["uri"]
            else:
                uri = github_release_upload(wheel, package, version, expected_sha256=record.get("wheel", {}).get("sha256"))
                append_external_record(package, version, record, uri, wheel, root)
            archived.append(uri)
        else:
            raise ValueError(f"unsupported storage backend: {storage.get('backend')}")
    for record_path in failures:
        record = read_json(record_path)
        append_failure_attempt(record["package"], record["version"], record, root)
    refresh_global_indexes(root)
    generate_simple_index(root)
    matrix_report = read_json(validated / "matrix-report.json", None)
    matrices_path = root / "metadata/matrices.json"
    matrices = read_json(matrices_path, {"runs": []})
    if matrix_report:
        run_id = matrix_report.get("run_id", "unknown")
        if not any(item.get("run_id") == run_id for item in matrices["runs"]):
            matrices["runs"].append(matrix_report)
            write_json(matrices_path, matrices)
    requests = root / "build-requests"
    release_index = read_json(root / "metadata/releases.json", {"packages": {}, "history": []})
    try:
        architectures = architectures_from_mapping(load_yaml(root / "config/architectures.yaml"))
        python_support = load_python_support(root / "metadata/python-versions.json")
    except Exception:
        architectures, python_support = {}, []
    archived_successes = set()
    for metadata_path in (root / "packages").glob("*/*/build-metadata.json"):
        package_metadata = read_json(metadata_path, {})
        for attempt in package_metadata.get("build_attempts", []):
            if attempt.get("status") == "validated":
                archived_successes.add((package_metadata.get("package", ""), package_metadata.get("version", ""),
                    attempt.get("python_version", ""), attempt.get("architecture", "")))
    for request_path in requests.glob("*/*.json"):
        request = read_json(request_path)
        package, version = request.get("package"), request.get("version")
        metadata = read_json(root / "packages" / str(package) / str(version) / "build-metadata.json", {"build_attempts": []})
        outcomes = {(attempt.get("python_version"), attempt.get("architecture")): attempt.get("status") for attempt in metadata.get("build_attempts", [])}
        recipe_path = root / "recipes" / f"{package}.yaml"
        if architectures and python_support and recipe_path.is_file():
            recipe = load_recipe(recipe_path)
            expected_entries = generate_matrix({(package, version): (version, recipe)}, python_support, architectures, archived_successes)
            expected = [entry.to_dict() for entry in expected_entries]
        else:
            expected = []
        eligible = [entry for entry in expected if entry.get("status") == "scheduled"]
        archived_skip = [entry for entry in expected if entry.get("skip_reason") == "a validated artifact for this combination is already archived"]
        complete = bool(eligible or archived_skip) and all(
            outcomes.get((entry.get("python_version"), entry.get("architecture"))) == "validated"
            for entry in [*eligible, *archived_skip]
        )
        if request.get("status") in {"approved", "awaiting_review", "partial"}:
            request["status"] = "completed" if complete else "partial"
            request["completed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds") if complete else None
            write_json(request_path, request)
            package_state = release_index.get("packages", {}).get(str(package), {})
            release_state = package_state.get("versions", {}).get(str(version))
            if release_state is not None:
                status = "archived" if complete else "partial"
                if release_state.get("build_status") != status:
                    release_state.setdefault("build_status_history", []).append({"status": status, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
                release_state["build_status"] = status
    write_json(root / "metadata/releases.json", release_index)
    print(json.dumps({"archived": archived, "failed_attempts": len(failures)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
