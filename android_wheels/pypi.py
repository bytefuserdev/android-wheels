from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

from packaging.version import InvalidVersion, Version


@dataclass(frozen=True)
class SourceRelease:
    package: str
    version: str
    url: str
    sha256: str
    filename: str
    upload_time: str


class PyPIError(RuntimeError):
    pass


def fetch_json(url: str, timeout: int = 30) -> dict:
    request = Request(url, headers={"User-Agent": "android-wheels/0.1"})
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def normalize_package_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def newest_stable_sdist(package: str, data: dict, specifier: str = "") -> SourceRelease:
    from packaging.specifiers import SpecifierSet

    try:
        constraint = SpecifierSet(specifier)
    except Exception as exc:
        raise PyPIError(f"invalid version constraint for {package}: {specifier}") from exc
    candidates: list[tuple[Version, str, dict]] = []
    for version_text, files in data.get("releases", {}).items():
        try:
            version = Version(version_text)
        except InvalidVersion:
            continue
        if version.is_prerelease or version.is_devrelease or not constraint.contains(version, prereleases=False):
            continue
        for file in files:
            if file.get("packagetype") == "sdist" and not file.get("yanked", False):
                digest = file.get("digests", {}).get("sha256", "")
                if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                    continue
                candidates.append((version, version_text, file))
    if not candidates:
        raise PyPIError(f"no stable, non-yanked sdist is available for {package}")
    _, version_text, file = max(candidates, key=lambda item: item[0])
    return SourceRelease(
        package=package,
        version=version_text,
        url=file["url"],
        sha256=file["digests"]["sha256"].lower(),
        filename=file["filename"],
        upload_time=file.get("upload_time_iso_8601", file.get("upload_time", "")),
    )


def get_latest_release(package: str, endpoint: str, specifier: str = "", fetcher=fetch_json) -> SourceRelease:
    data = fetcher(endpoint.format(package=package))
    return newest_stable_sdist(package, data, specifier)


def download_verified(release: SourceRelease, destination: str | Path, timeout: int = 120) -> Path:
    path = Path(destination)
    if Path(release.filename).name != release.filename or release.filename in {".", ".."}:
        raise PyPIError(f"unsafe source filename: {release.filename!r}")
    parsed_url = urlsplit(release.url)
    if parsed_url.scheme != "https" or not parsed_url.hostname or parsed_url.username or parsed_url.password:
        raise PyPIError("source archive URL must be an HTTPS URL without embedded credentials")
    path.parent.mkdir(parents=True, exist_ok=True)
    request = Request(release.url, headers={"User-Agent": "android-wheels/0.1"})
    digest = hashlib.sha256()
    temporary = path.with_suffix(path.suffix + ".part")
    try:
        with urlopen(request, timeout=timeout) as response, temporary.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                output.write(chunk)
        if digest.hexdigest() != release.sha256:
            temporary.unlink(missing_ok=True)
            raise PyPIError(f"SHA-256 mismatch for {release.filename}")
        temporary.replace(path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return path
