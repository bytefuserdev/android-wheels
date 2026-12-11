import hashlib
import io
import tarfile

from android_wheels.releases import discover_configured_releases


def make_sdist(path):
    with tarfile.open(path, "w:gz") as archive:
        body = b"from setuptools import setup\n"
        info = tarfile.TarInfo("demo-1.0/setup.py")
        info.size = len(body)
        archive.addfile(info, io.BytesIO(body))


def test_discovery_verifies_and_inspects_only_new_release(tmp_path, monkeypatch):
    (tmp_path / "recipes").mkdir()
    (tmp_path / "metadata").mkdir()
    (tmp_path / "recipes/demo.yaml").write_text("""pypi_name: demo
archive_name: demo
version_constraint: ""
review_status: reviewed
build:
  backend: setuptools
  adapter: tpip
""")
    body_path = tmp_path / "source.tar.gz"
    make_sdist(body_path)
    digest = hashlib.sha256(body_path.read_bytes()).hexdigest()
    data = {"releases": {"1.0": [{"packagetype": "sdist", "filename": "demo-1.0.tar.gz",
        "url": "https://files.pythonhosted.org/demo-1.0.tar.gz", "digests": {"sha256": digest}, "yanked": False}]}}
    calls = []

    def download(release, destination):
        calls.append(release.version)
        from pathlib import Path
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body_path.read_bytes())
        return target

    monkeypatch.setattr("android_wheels.releases.download_verified", download)
    settings = {"pypi_json_url": "https://pypi.org/pypi/{package}/json"}
    first = discover_configured_releases(tmp_path, settings, lambda _url: data)
    assert first["new_releases"][0]["version"] == "1.0"
    saved = __import__("json").loads((tmp_path / "metadata/releases.json").read_text())
    inspection = saved["packages"]["demo"]["versions"]["1.0"]["source_inspection"]
    assert inspection["build_backend"] == "setuptools (legacy setup.py)"
    assert inspection["source_files_executed"] is False
    second = discover_configured_releases(tmp_path, settings, lambda _url: data)
    assert second["new_releases"] == []
    assert calls == ["1.0"]


def test_discovery_records_digest_change_without_overwriting_history(tmp_path, monkeypatch):
    (tmp_path / "recipes").mkdir()
    (tmp_path / "metadata").mkdir()
    (tmp_path / "recipes/demo.yaml").write_text("""pypi_name: demo
archive_name: demo
review_status: reviewed
build:
  backend: setuptools
  adapter: tpip
""")
    import json
    old = {"packages": {"demo": {"versions": {"1.0": {"source_sha256": "a" * 64}}}}, "history": []}
    (tmp_path / "metadata/releases.json").write_text(json.dumps(old))
    data = {"releases": {"1.0": [{"packagetype": "sdist", "filename": "demo-1.0.tar.gz",
        "url": "https://files.pythonhosted.org/demo-1.0.tar.gz", "digests": {"sha256": "b" * 64}, "yanked": False}]}}
    result = discover_configured_releases(tmp_path, {"pypi_json_url": "https://pypi.org/pypi/{package}/json"}, lambda _url: data)
    saved = json.loads((tmp_path / "metadata/releases.json").read_text())
    assert not result["new_releases"]
    assert saved["packages"]["demo"]["versions"]["1.0"]["source_sha256"] == "a" * 64
    assert saved["security_events"][0]["observed_sha256"] == "b" * 64
