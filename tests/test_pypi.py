import hashlib
import io

import pytest

from android_wheels.pypi import PyPIError, SourceRelease, download_verified, newest_stable_sdist


def file(version, *, yanked=False, suffix="tar.gz"):
    return {"packagetype": "sdist", "filename": f"demo-{version}.{suffix}", "url": "https://files.pythonhosted.org/demo.tar.gz",
            "digests": {"sha256": "a" * 64}, "yanked": yanked, "upload_time_iso_8601": "2026-01-01T00:00:00Z"}


def test_selects_latest_stable_non_yanked_source():
    data = {"releases": {"1.0.0": [file("1.0.0")], "2.0.0rc1": [file("2.0.0rc1")],
                          "2.0.0": [file("2.0.0", yanked=True)], "1.9.0": [file("1.9.0")]}}
    release = newest_stable_sdist("demo", data)
    assert release.version == "1.9.0"


def test_specifier_restricts_discovery():
    release = newest_stable_sdist("demo", {"releases": {"1.5": [file("1.5")], "2.0": [file("2.0")]}}, "<2")
    assert release.version == "1.5"


def test_verified_download_checks_digest_and_cleans_failed_partial(monkeypatch, tmp_path):
    content = b"verified"
    release = SourceRelease("demo", "1.0", "https://files.pythonhosted.org/demo.tar.gz",
                            hashlib.sha256(content).hexdigest(), "demo.tar.gz", "")
    monkeypatch.setattr("android_wheels.pypi.urlopen", lambda *args, **kwargs: io.BytesIO(content))
    path = download_verified(release, tmp_path / "demo.tar.gz")
    assert path.read_bytes() == content
    bad = SourceRelease("demo", "1.0", release.url, "0" * 64, release.filename, "")
    with pytest.raises(PyPIError, match="mismatch"):
        download_verified(bad, tmp_path / "bad.tar.gz")
    assert not (tmp_path / "bad.tar.gz.part").exists()


def test_download_rejects_unsafe_filename_or_non_https():
    bad_name = SourceRelease("demo", "1", "https://files.pythonhosted.org/x", "a" * 64, "../demo.tar.gz", "")
    with pytest.raises(PyPIError, match="filename"):
        download_verified(bad_name, "/tmp/safe.tar.gz")
    bad_url = SourceRelease("demo", "1", "http://files.pythonhosted.org/x", "a" * 64, "demo.tar.gz", "")
    with pytest.raises(PyPIError, match="HTTPS"):
        download_verified(bad_url, "/tmp/safe.tar.gz")
