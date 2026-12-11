from __future__ import annotations

import tarfile
import zipfile
from pathlib import PurePosixPath


_NATIVE_SUFFIX_LANGUAGES = {
    ".c": "C", ".cc": "C++", ".cpp": "C++", ".cxx": "C++",
    ".rs": "Rust", ".f": "Fortran", ".f90": "Fortran", ".f95": "Fortran",
    ".pyx": "Cython", ".pxd": "Cython",
}
_AUXILIARY_SOURCE_PARTS = {"doc", "docs", "example", "examples", "test", "tests", "test cases"}


def _is_auxiliary_source(name: str) -> bool:
    parents = {part.casefold() for part in PurePosixPath(name).parts[:-1]}
    return bool(parents & _AUXILIARY_SOURCE_PARTS)


class InspectionError(ValueError):
    pass


def _safe_path(name: str) -> bool:
    path = PurePosixPath(name)
    return not path.is_absolute() and ".." not in path.parts


def inspect_sdist(path: str) -> dict:
    """Read build metadata and file names without importing or executing package code."""
    files: dict[str, bytes] = {}
    file_depths: dict[str, int] = {}
    languages: set[str] = set()
    auxiliary_languages: set[str] = set()
    try:
        if tarfile.is_tarfile(path):
            with tarfile.open(path, "r:*") as archive:
                for member in archive.getmembers():
                    if not _safe_path(member.name):
                        raise InspectionError(f"unsafe path in source archive: {member.name}")
                    if not member.isfile():
                        continue
                    basename = PurePosixPath(member.name).name
                    suffix = PurePosixPath(basename).suffix.lower()
                    language = _NATIVE_SUFFIX_LANGUAGES.get(suffix)
                    if language:
                        (auxiliary_languages if _is_auxiliary_source(member.name) else languages).add(language)
                    depth = len(PurePosixPath(member.name).parts)
                    if (basename in {"pyproject.toml", "setup.py", "setup.cfg", "Cargo.toml", "CMakeLists.txt", "meson.build"}
                            and member.size < 2_000_000 and depth < file_depths.get(basename, 1_000_000)):
                        stream = archive.extractfile(member)
                        if stream:
                            files[basename] = stream.read()
                            file_depths[basename] = depth
        elif zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                for member in archive.infolist():
                    if not _safe_path(member.filename):
                        raise InspectionError(f"unsafe path in source archive: {member.filename}")
                    basename = PurePosixPath(member.filename).name
                    suffix = PurePosixPath(basename).suffix.lower()
                    language = _NATIVE_SUFFIX_LANGUAGES.get(suffix)
                    if language:
                        (auxiliary_languages if _is_auxiliary_source(member.filename) else languages).add(language)
                    depth = len(PurePosixPath(member.filename).parts)
                    if (basename in {"pyproject.toml", "setup.py", "setup.cfg", "Cargo.toml", "CMakeLists.txt", "meson.build"}
                            and member.file_size < 2_000_000 and depth < file_depths.get(basename, 1_000_000)):
                        files[basename] = archive.read(member)
                        file_depths[basename] = depth
        else:
            raise InspectionError("unrecognized source archive format")
    except (tarfile.TarError, zipfile.BadZipFile, OSError) as exc:
        raise InspectionError(f"cannot inspect source archive: {exc}") from exc
    decoded = {name: body.decode("utf-8", errors="replace") for name, body in files.items()}
    pyproject = decoded.get("pyproject.toml", "")
    backend = "unknown"
    for line in pyproject.splitlines():
        if line.strip().startswith("build-backend") and "=" in line:
            backend = line.split("=", 1)[1].strip().strip("\"'")
            break
    if backend == "unknown" and "setup.py" in decoded:
        backend = "setuptools (legacy setup.py)"
    native_files = any(language in languages for language in ("C", "C++", "Rust", "Fortran", "Cython"))
    return {
        "build_backend": backend,
        "native_languages": sorted(languages),
        "auxiliary_native_languages": sorted(auxiliary_languages),
        "native_code_detected": native_files,
        "files_inspected": sorted(decoded),
        "source_files_executed": False,
        "cargo_manifest_present": "Cargo.toml" in decoded,
        "cmake_present": "CMakeLists.txt" in decoded,
        "meson_present": "meson.build" in decoded,
    }
