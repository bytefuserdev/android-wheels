import hashlib
import io
import json
import tarfile
from types import SimpleNamespace

from android_wheels.build import build_in_termux_docker
from android_wheels.models import Architecture, PackageRecipe
from android_wheels.pypi import SourceRelease


def test_termux_docker_build_uses_read_only_verified_source_and_dynamic_android_api(tmp_path, monkeypatch):
    source_bytes = io.BytesIO()
    with tarfile.open(fileobj=source_bytes, mode="w:gz") as archive:
        body = b"from setuptools import setup\n"
        member = tarfile.TarInfo("demo-1.0/setup.py")
        member.size = len(body)
        archive.addfile(member, io.BytesIO(body))
    archive_bytes = source_bytes.getvalue()
    release = SourceRelease("demo", "1.0", "https://files.pythonhosted.org/demo.tar.gz",
        hashlib.sha256(archive_bytes).hexdigest(), "demo-1.0.tar.gz", "2026-01-01T00:00:00Z")

    def write_source(_release, destination):
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(archive_bytes)
        return destination

    monkeypatch.setattr("android_wheels.build.download_verified", write_source)
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[1] == "pull":
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if command[1:3] == ["image", "inspect"]:
            return SimpleNamespace(returncode=0, stdout='["termux/termux-docker@sha256:abc"]', stderr="")
        if command[1] == "run":
            work_dir = tmp_path / "work"
            (work_dir / "out").mkdir(parents=True, exist_ok=True)
            (work_dir / "out/demo-1.0-cp314-cp314-android_24_arm64_v8a.whl").write_bytes(b"wheel")
            (work_dir / "out/build-environment.json").write_text(json.dumps({"android_api_level": 24}))
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        raise AssertionError(command)

    monkeypatch.setattr("android_wheels.build.subprocess.run", fake_run)
    architecture = Architecture("aarch64", "aarch64", "arm64-v8a", "arm64_v8a", "linux/arm64", 183)
    recipe = PackageRecipe(name="demo", archive_name="demo", build_backend="setuptools", build_adapter="tpip",
        system_dependencies=["clang"], native_languages=["C"], build_dependencies=["setuptools"])
    result = build_in_termux_docker(release, recipe, architecture, "3.14", "cp314", tmp_path / "work")

    run_command = calls[-1]
    volume_arguments = [run_command[index + 1] for index, item in enumerate(run_command[:-1]) if item == "-v"]
    assert any(item.endswith(":ro") and "/work/source/demo-1.0.tar.gz:ro" in item for item in volume_arguments)
    script = run_command[-1]
    assert "tpip setup" in script
    assert "__ANDROID_API__" in script
    assert result["source_sha256"] == release.sha256
    assert result["docker_image_digest"] == "termux/termux-docker@sha256:abc"
