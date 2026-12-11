from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote
import warnings
from datetime import datetime, timezone
from pathlib import Path

from packaging.version import Version

from android_wheels.metadata import read_json, write_json


class ArchiveError(RuntimeError):
    pass


def _safe_component(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", value) or value in {".", ".."}:
        raise ArchiveError(f"unsafe archive path component: {value!r}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _archive_directory(root: Path, package: str, version: str) -> Path:
    directory = root / "packages" / package / version
    resolved = directory.resolve()
    if not resolved.is_relative_to(root):
        raise ArchiveError(f"archive path escapes repository root: {directory}")
    directory.mkdir(parents=True, exist_ok=True)
    resolved = directory.resolve()
    if not resolved.is_relative_to(root):
        raise ArchiveError(f"archive path escapes repository root: {directory}")
    return resolved


def append_archive(wheel: str | Path, package: str, version: str, record: dict, root: str | Path = ".",
                   large_warning_bytes: int = 52_428_800, hard_limit_bytes: int = 100_000_000) -> Path:
    source = Path(wheel)
    target_root = Path(root).resolve()
    package_component = _safe_component(package.lower())
    version_component = _safe_component(version)
    try:
        Version(version_component)
    except Exception as exc:
        raise ArchiveError(f"invalid package version: {version}") from exc
    if not source.is_file() or source.suffix != ".whl":
        raise ArchiveError("archive storage accepts existing .whl files only")
    if source.stat().st_size > hard_limit_bytes:
        raise ArchiveError(f"{source.name} exceeds configured Git file limit; configure external release storage")
    archived_wheel_bytes = sum(path.stat().st_size for path in (target_root / "packages").glob("**/*.whl") if path.is_file()) if (target_root / "packages").exists() else 0
    estimated_wheel_bytes_after = archived_wheel_bytes + source.stat().st_size
    if source.stat().st_size > large_warning_bytes:
        warnings.warn(
            f"large wheel ({source.stat().st_size} bytes): {source.name}; archived wheels use "
            f"{archived_wheel_bytes} bytes and are estimated to use {estimated_wheel_bytes_after} bytes after this append",
            stacklevel=2)
    package_dir = _archive_directory(target_root, package_component, version_component)
    destination_dir = package_dir / "dist"
    if not destination_dir.resolve().is_relative_to(target_root):
        raise ArchiveError(f"archive path escapes repository root: {destination_dir}")
    destination_dir.mkdir(exist_ok=True)
    if not destination_dir.resolve().is_relative_to(target_root):
        raise ArchiveError(f"archive path escapes repository root: {destination_dir}")
    destination = destination_dir / source.name
    metadata_path = package_dir / "build-metadata.json"
    if metadata_path.is_symlink():
        raise ArchiveError(f"metadata path must not be a symlink: {metadata_path}")
    metadata = read_json(metadata_path, {"package": package_component, "version": version_component, "build_attempts": []})
    if metadata.get("package") != package_component or metadata.get("version") != version_component:
        raise ArchiveError(f"metadata identity mismatch: {metadata_path}")
    attempts = metadata.setdefault("build_attempts", [])
    source_digest = _sha256(source)
    wheel_record = record.get("wheel") or {}
    expected_digest = wheel_record.get("sha256")
    if expected_digest and expected_digest != source_digest:
        raise ArchiveError("wheel checksum differs from the validated build record")
    if wheel_record.get("filename") not in {None, source.name}:
        raise ArchiveError("wheel filename differs from the validated build record")
    existing_attempt = next((item for item in attempts if item.get("build_id") == record.get("build_id")), None)
    if destination.exists():
        if existing_attempt and existing_attempt.get("status") == "validated" and _sha256(destination) == source_digest and existing_attempt.get("wheel", {}).get("sha256") == source_digest:
            return destination
        raise ArchiveError(f"refusing to overwrite archived artifact: {destination}")
    if existing_attempt:
        raise ArchiveError(f"build attempt id already exists with another artifact: {record.get('build_id')}")
    temporary_name = None
    destination_created = False
    try:
        with tempfile.NamedTemporaryFile("wb", dir=destination_dir, prefix=".wheel-", suffix=".tmp", delete=False) as output_stream:
            temporary_name = output_stream.name
            with source.open("rb") as input_stream:
                shutil.copyfileobj(input_stream, output_stream)
            output_stream.flush()
            os.fsync(output_stream.fileno())
        if _sha256(Path(temporary_name)) != source_digest:
            raise ArchiveError("wheel changed while it was being staged for archive")
        with Path(temporary_name).open("rb") as input_stream, destination.open("xb") as output_stream:
            destination_created = True
            shutil.copyfileobj(input_stream, output_stream)
            output_stream.flush()
            os.fsync(output_stream.fileno())
    except FileExistsError as exc:
        raise ArchiveError(f"refusing to overwrite archived artifact: {destination}") from exc
    except Exception:
        if destination_created:
            destination.unlink(missing_ok=True)
        raise
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)
    record = dict(record)
    if not isinstance(record.get("wheel"), dict):
        record["wheel"] = {}
    record["wheel"].update({"filename": source.name, "sha256": source_digest, "size_bytes": destination.stat().st_size})
    record["archive_growth_estimate"] = {
        "archived_wheel_bytes_before": archived_wheel_bytes,
        "added_wheel_bytes": destination.stat().st_size,
        "archived_wheel_bytes_after": archived_wheel_bytes + destination.stat().st_size,
    }
    record.setdefault("archived_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    record.setdefault("status", "validated")
    attempts.append(record)
    try:
        write_json(metadata_path, metadata)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return destination


def github_release_upload(wheel: str | Path, package: str, version: str, repository: str | None = None,
                          expected_sha256: str | None = None) -> str:
    """Append a wheel to a GitHub Release without clobbering an existing asset."""
    source = Path(wheel)
    if not source.is_file() or source.suffix != ".whl":
        raise ArchiveError("GitHub Releases storage accepts existing .whl files only")
    if expected_sha256 and _sha256(source) != expected_sha256:
        raise ArchiveError("wheel checksum differs from the validated build record")
    repo = repository or os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        raise ArchiveError("GITHUB_REPOSITORY is required for GitHub Releases storage")
    package_component = _safe_component(package.lower())
    version_component = _safe_component(version)
    try:
        Version(version_component)
    except Exception as exc:
        raise ArchiveError(f"invalid package version: {version}") from exc
    if source.name != Path(source.name).name or not source.name.endswith(".whl"):
        raise ArchiveError("GitHub Releases storage accepts wheel files only")
    tag = f"wheel-{package_component}-{version_component}"
    view = subprocess.run(["gh", "release", "view", tag, "--repo", repo, "--json", "assets"], capture_output=True, text=True)
    if view.returncode:
        create = subprocess.run(["gh", "release", "create", tag, "--repo", repo, "--title", tag, "--notes", "Android Wheels append-only artifacts"], check=False)
        if create.returncode:
            raise ArchiveError(f"could not create GitHub Release {tag}: {create.stderr}")
    else:
        assets = json.loads(view.stdout).get("assets", [])
        if any(asset.get("name") == source.name for asset in assets):
            raise ArchiveError(f"GitHub Release already contains {source.name}; refusing replacement")
    upload = subprocess.run(["gh", "release", "upload", tag, str(source), "--repo", repo], capture_output=True, text=True)
    if upload.returncode:
        raise ArchiveError(f"could not upload {source.name}: {upload.stderr}")
    return f"https://github.com/{repo}/releases/download/{tag}/{quote(source.name)}"


def append_external_record(package: str, version: str, record: dict, artifact_uri: str,
                           wheel: str | Path, root: str | Path = ".") -> None:
    """Record a previously uploaded GitHub Release asset, preserving all earlier attempts."""
    target_root = Path(root).resolve()
    package_component = _safe_component(package.lower())
    version_component = _safe_component(version)
    try:
        Version(version_component)
    except Exception as exc:
        raise ArchiveError(f"invalid package version: {version}") from exc
    if not artifact_uri.startswith("https://"):
        raise ArchiveError("external artifact URI must use HTTPS")
    wheel_path = Path(wheel)
    expected_digest = (record.get("wheel") or {}).get("sha256")
    if expected_digest and _sha256(wheel_path) != expected_digest:
        raise ArchiveError("wheel checksum differs from the validated build record")
    package_dir = _archive_directory(target_root, package_component, version_component)
    metadata_path = package_dir / "build-metadata.json"
    if metadata_path.is_symlink():
        raise ArchiveError(f"metadata path must not be a symlink: {metadata_path}")
    metadata = read_json(metadata_path, {"package": package_component, "version": version_component, "build_attempts": []})
    if metadata.get("package") != package_component or metadata.get("version") != version_component:
        raise ArchiveError(f"metadata identity mismatch: {metadata_path}")
    attempts = metadata.setdefault("build_attempts", [])
    if any(item.get("build_id") == record.get("build_id") for item in attempts):
        raise ArchiveError(f"duplicate build attempt id: {record.get('build_id')}")
    record = dict(record)
    if not isinstance(record.get("wheel"), dict):
        record["wheel"] = {}
    record["wheel"].update({"filename": wheel_path.name, "sha256": _sha256(wheel_path),
                            "size_bytes": wheel_path.stat().st_size, "uri": artifact_uri})
    record.setdefault("status", "validated")
    record.setdefault("archived_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    attempts.append(record)
    write_json(metadata_path, metadata)


def append_failure_attempt(package: str, version: str, record: dict, root: str | Path = ".") -> None:
    """Append a failed build/validation attempt without touching successful artifacts."""
    target_root = Path(root).resolve()
    package_component = _safe_component(package.lower())
    version_component = _safe_component(version)
    try:
        Version(version_component)
    except Exception as exc:
        raise ArchiveError(f"invalid package version: {version}") from exc
    package_dir = _archive_directory(target_root, package_component, version_component)
    metadata_path = package_dir / "build-metadata.json"
    if metadata_path.is_symlink():
        raise ArchiveError(f"metadata path must not be a symlink: {metadata_path}")
    metadata = read_json(metadata_path, {"package": package_component, "version": version_component, "build_attempts": []})
    if metadata.get("package") != package_component or metadata.get("version") != version_component:
        raise ArchiveError(f"metadata identity mismatch: {metadata_path}")
    attempts = metadata.setdefault("build_attempts", [])
    if any(item.get("build_id") == record.get("build_id") for item in attempts):
        return
    failed = dict(record)
    failed["status"] = "failed"
    failed.setdefault("archived_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    attempts.append(failed)
    write_json(metadata_path, metadata)
