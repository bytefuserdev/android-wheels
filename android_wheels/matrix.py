from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from android_wheels.models import BuildMatrixEntry, PackageRecipe, PythonSupport


def generate_matrix(packages: dict[tuple[str, str], tuple[str, PackageRecipe]], python_support: list[PythonSupport], architectures: dict, archived_successes: set[tuple[str, str, str, str]] | None = None) -> list[BuildMatrixEntry]:
    entries: list[BuildMatrixEntry] = []
    archived_successes = archived_successes or set()
    for _request_key, (version, recipe) in sorted(packages.items()):
        name = recipe.archive_name
        for support in python_support:
            for architecture in architectures:
                reason = None
                if (name, version, support.cpython_version, architecture) in archived_successes:
                    reason = "a validated artifact for this combination is already archived"
                elif architecture not in support.architectures:
                    reason = "Termux package repository does not publish Python for this architecture"
                elif recipe.only_arches and architecture not in recipe.only_arches:
                    reason = "excluded by recipe architecture allowlist"
                elif architecture in recipe.exclude_arches:
                    reason = "excluded by package recipe"
                elif recipe.python_versions and support.cpython_version not in recipe.python_versions:
                    reason = "Python version is outside recipe allowlist"
                elif support.cpython_version in recipe.exclude_python_versions:
                    reason = "excluded by package recipe Python version restriction"
                entries.append(BuildMatrixEntry(package=name, version=version, python_version=support.cpython_version,
                    abi_tag=support.abi_tag, architecture=architecture,
                    status="skipped" if reason else "scheduled", skip_reason=reason))
    return entries


def load_python_support(path: str | Path) -> list[PythonSupport]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [PythonSupport(**{**item, "architectures": tuple(item["architectures"])}) for item in data.get("supported", [])]


def github_matrix(entries: Iterable[BuildMatrixEntry]) -> dict:
    return {"include": [entry.to_dict() for entry in entries if entry.status == "scheduled"]}
