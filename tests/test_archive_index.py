import json

import pytest

from android_wheels.index import generate_simple_index
from android_wheels.metadata import read_json
from android_wheels.storage.archive import ArchiveError, append_archive, append_failure_attempt


def test_archive_is_append_only_and_duplicate_publish_is_idempotent(tmp_path, wheel_factory):
    source = wheel_factory(tmp_path / "source")
    record = {"build_id": "build-1", "status": "validated", "python_version": "3.14", "architecture": "aarch64", "wheel": {"sha256": ""}}
    archived = append_archive(source, "numpy", "1.0", record, tmp_path)
    assert archived.exists()
    assert append_archive(source, "numpy", "1.0", record, tmp_path) == archived
    other = {**record, "build_id": "build-2"}
    with pytest.raises(ArchiveError, match="overwrite"):
        append_archive(source, "numpy", "1.0", other, tmp_path)
    metadata = read_json(tmp_path / "packages/numpy/1.0/build-metadata.json")
    assert [item["build_id"] for item in metadata["build_attempts"]] == ["build-1"]


def test_failed_attempt_does_not_remove_a_success_and_index_lists_only_validated(tmp_path, wheel_factory):
    source = wheel_factory(tmp_path / "source")
    append_archive(source, "numpy", "1.0", {"build_id": "good", "status": "validated", "python_version": "3.14", "architecture": "aarch64", "wheel": {}}, tmp_path)
    append_failure_attempt("numpy", "1.0", {"build_id": "failure", "status": "built", "python_version": "3.14", "architecture": "arm"}, tmp_path)
    page_paths = generate_simple_index(tmp_path)
    package_page = tmp_path / "simple/numpy/index.html"
    contents = package_page.read_text()
    assert "numpy-1.0-cp314-cp314-android_24_arm64_v8a.whl" in contents
    assert len(page_paths) == 2
    assert len(read_json(tmp_path / "packages/numpy/1.0/build-metadata.json")["build_attempts"]) == 2


def test_archive_rejects_path_traversal_and_external_index_uri(tmp_path, wheel_factory):
    source = wheel_factory(tmp_path / "source")
    with pytest.raises(ArchiveError, match="unsafe archive path"):
        append_archive(source, "../numpy", "1.0", {"build_id": "x"}, tmp_path)
    metadata = tmp_path / "packages/numpy/1.0/build-metadata.json"
    metadata.parent.mkdir(parents=True)
    metadata.write_text(json.dumps({"package": "numpy", "version": "1.0", "build_attempts": [
        {"status": "validated", "wheel": {"filename": "bad/../wheel.whl", "uri": "https://example.invalid/wheel.whl"}}
    ]}))
    generate_simple_index(tmp_path)
    assert not (tmp_path / "simple/numpy/index.html").exists()


def test_archive_rejects_symlink_escape_and_modified_validated_wheel(tmp_path, wheel_factory):
    source = wheel_factory(tmp_path / "source")
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    packages = tmp_path / "packages"
    packages.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ArchiveError, match="escapes repository root"):
        append_archive(source, "numpy", "1.0", {"build_id": "escape"}, tmp_path)
    assert list(outside.iterdir()) == []
    packages.unlink()
    outside.rmdir()
    record = {"build_id": "modified", "wheel": {"sha256": "0" * 64}}
    with pytest.raises(ArchiveError, match="checksum differs"):
        append_archive(source, "numpy", "1.0", record, tmp_path)
