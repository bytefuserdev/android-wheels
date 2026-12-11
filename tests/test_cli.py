import json
from types import SimpleNamespace

import pytest

import android_wheels.cli as cli
from android_wheels.models import Architecture, PackageRecipe
from android_wheels.pypi import SourceRelease


def test_build_failure_writes_report_without_referencing_unset_result(tmp_path, monkeypatch):
    root = tmp_path
    architecture = Architecture("aarch64", "aarch64", "arm64-v8a", "arm64_v8a", "linux/arm64", 183)
    recipe = PackageRecipe(name="demo", archive_name="demo", build_backend="setuptools", build_adapter="tpip",
                           review_status="reviewed")
    release = SourceRelease("demo", "1.0", "https://files.pythonhosted.org/demo.tar.gz", "a" * 64,
                            "demo-1.0.tar.gz", "2026-01-01T00:00:00Z")
    monkeypatch.setattr(cli, "_repo", lambda _root: root)
    monkeypatch.setattr(cli, "_load_base", lambda _root: ({"pypi_json_url": "https://pypi.org/pypi/{package}/json",
        "termux_docker_image": "termux/termux-docker", "termux_docker_tag": "latest"}, {"aarch64": architecture}))
    monkeypatch.setattr(cli, "load_recipe", lambda _path: recipe)
    monkeypatch.setattr(cli, "release_for_version", lambda *_args: release)

    def fail_build(*_args, **_kwargs):
        raise RuntimeError("Docker unavailable")

    monkeypatch.setattr(cli, "build_in_termux_docker", fail_build)
    args = SimpleNamespace(root=str(root), package="demo", version="1.0", architecture="aarch64",
        revision=1, python_version="3.14", abi_tag="cp314", source_sha256=None, source_url=None,
        run_id="local", run_attempt="1", report=str(root / "report.json"))
    with pytest.raises(RuntimeError, match="Docker unavailable"):
        cli.cmd_build(args)
    report = json.loads((root / "report.json").read_text())
    assert report["status"] == "failed"
    assert report["failure_details"] == "Docker unavailable"
    assert report["source_inspection"] is None


def test_discovery_repairs_missing_build_request_without_replacing_existing_state(tmp_path, monkeypatch):
    (tmp_path / "metadata").mkdir()
    (tmp_path / "build-requests").mkdir()
    state = {"packages": {"demo": {"versions": {"1.0": {
        "status": "discovered", "recipe": "recipes/demo.yaml", "source_url": "https://files.pythonhosted.org/demo.tar.gz",
        "source_filename": "demo-1.0.tar.gz", "source_sha256": "b" * 64, "source_inspection": {"native_languages": ["C"]}
    }}}}}
    (tmp_path / "metadata/releases.json").write_text(json.dumps(state))
    monkeypatch.setattr(cli, "_repo", lambda _root: tmp_path)
    monkeypatch.setattr(cli, "load_yaml", lambda _path: {"pypi_json_url": "unused"})
    monkeypatch.setattr(cli, "discover_configured_releases", lambda *_args: {"new_releases": [], "errors": [], "package_count": 1})
    args = SimpleNamespace(root=str(tmp_path))

    cli.cmd_discover(args)
    request_path = tmp_path / "build-requests/demo/1.0.json"
    request = json.loads(request_path.read_text())
    assert request["status"] == "awaiting_review"
    assert request["source_sha256"] == "b" * 64
    request["status"] = "completed"
    request_path.write_text(json.dumps(request))
    cli.cmd_discover(args)
    assert json.loads(request_path.read_text())["status"] == "completed"


def test_manual_python_override_requires_explicit_architecture(tmp_path, monkeypatch):
    architecture = Architecture("aarch64", "aarch64", "arm64-v8a", "arm64_v8a", "linux/arm64", 183)
    monkeypatch.setattr(cli, "_repo", lambda _root: tmp_path)
    monkeypatch.setattr(cli, "_load_base", lambda _root: ({}, {"aarch64": architecture}))
    args = SimpleNamespace(root=str(tmp_path), manual_override="3.14", override_architecture=None)
    with pytest.raises(ValueError, match="requires at least one"):
        cli.cmd_detect_python(args)
