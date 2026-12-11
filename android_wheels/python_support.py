from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.request import Request, urlopen

from packaging.version import InvalidVersion, Version

from android_wheels.models import PythonSupport


class PythonDetectionError(RuntimeError):
    pass


def fetch_text(url: str, timeout: int = 30) -> str:
    request = Request(url, headers={"User-Agent": "android-wheels/0.1 (+https://github.com/)"})
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def parse_python_package_version(build_sh: str) -> str:
    match = re.search(r"^\s*TERMUX_PKG_VERSION\s*=\s*(?:\(\s*)?['\"]?([0-9]+\.[0-9]+(?:\.[0-9]+)?)", build_sh, re.M)
    if not match:
        raise PythonDetectionError("could not extract CPython source version from Termux packages/python/build.sh")
    try:
        return str(Version(match.group(1)))
    except InvalidVersion as exc:
        raise PythonDetectionError("Termux Python source version is invalid") from exc


def parse_packages_index(text: str) -> dict[str, dict[str, str]]:
    packages: dict[str, dict[str, str]] = {}
    for block in re.split(r"\n\s*\n", text):
        fields: dict[str, str] = {}
        for line in block.splitlines():
            if line and not line[0].isspace() and ": " in line:
                key, value = line.split(": ", 1)
                fields[key] = value
        name = fields.get("Package")
        if name:
            packages[name] = fields
    return packages


def detect_python_support(definition_text: str, package_indexes: dict[str, str], definition_url: str,
                          repository_url_template: str, detected_at: str | None = None) -> PythonSupport:
    source_version = parse_python_package_version(definition_text)
    active_arches: list[str] = []
    for arch, index_text in package_indexes.items():
        package = parse_packages_index(index_text).get("python")
        if package is None:
            continue
        version = package.get("Version", "").split("-", 1)[0]
        if version == source_version:
            active_arches.append(arch)
    if not active_arches:
        raise PythonDetectionError("Termux Python source definition is absent or stale in current binary repository metadata")
    major_minor = ".".join(source_version.split(".")[:2])
    digits = "".join(major_minor.split("."))
    return PythonSupport(
        package_version=source_version,
        cpython_version=major_minor,
        abi_tag=f"cp{digits}",
        architectures=tuple(active_arches),
        detected_at=detected_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        definition_url=definition_url,
        repository_url=repository_url_template,
    )


def discover_current_python(definition_url: str, repository_url_template: str, arches: list[str], fetcher=fetch_text) -> PythonSupport:
    definition = fetcher(definition_url)
    indexes: dict[str, str] = {}
    failures: list[str] = []
    for arch in arches:
        url = repository_url_template.format(arch=arch)
        try:
            indexes[arch] = fetcher(url)
        except Exception as exc:
            failures.append(f"{arch}: {exc}")
    if failures:
        raise PythonDetectionError("incomplete Termux package metadata; detection failed safely: " + "; ".join(failures))
    return detect_python_support(definition, indexes, definition_url, repository_url_template)
