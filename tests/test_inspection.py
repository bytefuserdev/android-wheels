import io
import tarfile

import pytest

from android_wheels.inspection import InspectionError, inspect_sdist


def make_tar(path, members):
    with tarfile.open(path, "w:gz") as archive:
        for name, body in members:
            info = tarfile.TarInfo(name)
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))


def test_inspection_detects_language_and_backend_without_execution(tmp_path):
    archive = tmp_path / "demo.tar.gz"
    make_tar(archive, [("demo-1.0/pyproject.toml", b'[build-system]\nbuild-backend = "maturin"'),
                       ("demo-1.0/src/lib.rs", b"fn main() {}"),
                       ("demo-1.0/setup.py", b"raise RuntimeError('must not execute')")])
    result = inspect_sdist(str(archive))
    assert result["build_backend"] == "maturin"
    assert result["native_languages"] == ["Rust"]
    assert result["source_files_executed"] is False


def test_inspection_rejects_tar_path_traversal(tmp_path):
    archive = tmp_path / "bad.tar.gz"
    make_tar(archive, [("../escape.py", b"bad")])
    with pytest.raises(InspectionError, match="unsafe path"):
        inspect_sdist(str(archive))
