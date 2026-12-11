from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from android_wheels.config import load_yaml
from android_wheels.models import PackageRecipe


class RecipeError(ValueError):
    pass


def load_recipe(path: str | Path) -> PackageRecipe:
    data = load_yaml(path)
    name = str(data.get("pypi_name", data.get("name", ""))).strip()
    if not name:
        raise RecipeError(f"{path}: pypi_name is required")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise RecipeError(f"{path}: unsafe pypi_name")
    if not isinstance(data.get("build", {}), dict):
        raise RecipeError(f"{path}: build must be a mapping")
    result = PackageRecipe.from_mapping(data)
    if result.name != name:
        raise RecipeError(f"{path}: recipe name must be a string matching pypi_name")
    if not isinstance(result.archive_name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", result.archive_name):
        raise RecipeError(f"{path}: unsafe archive_name")
    if not isinstance(result.build_backend, str) or not result.build_backend.strip():
        raise RecipeError(f"{path}: build backend must be a non-empty string")
    if result.build_adapter != "tpip":
        raise RecipeError(f"{path}: unsupported build_adapter {result.build_adapter!r}")
    if result.review_status not in {"reviewed", "unreviewed"}:
        raise RecipeError(f"{path}: review_status must be reviewed or unreviewed")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", result.source_dir_name):
        raise RecipeError(f"{path}: unsafe source_dir_name")
    for field_name in ("import_names", "native_languages", "build_dependencies", "runtime_dependencies",
                       "system_dependencies", "compilers", "validation_system_dependencies", "pip_args",
                       "patches", "exclude_arches", "only_arches", "python_versions", "exclude_python_versions"):
        value = getattr(result, field_name)
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise RecipeError(f"{path}: {field_name} must be a list of strings")
    if not isinstance(result.env, dict) or any(not isinstance(key, str) or not isinstance(value, str) for key, value in result.env.items()):
        raise RecipeError(f"{path}: env must be a string-to-string mapping")
    if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) for key in result.env):
        raise RecipeError(f"{path}: invalid environment variable name")
    for import_name in result.import_names:
        if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", import_name):
            raise RecipeError(f"{path}: invalid import name {import_name!r}")
    if result.version_constraint:
        from packaging.specifiers import InvalidSpecifier, SpecifierSet
        try:
            SpecifierSet(result.version_constraint)
        except InvalidSpecifier as exc:
            raise RecipeError(f"{path}: invalid version_constraint") from exc
    for dependency in result.system_dependencies + result.validation_system_dependencies:
        if not re.fullmatch(r"[A-Za-z0-9+_.-]+", dependency):
            raise RecipeError(f"{path}: invalid Termux package dependency {dependency!r}")
    for arch in result.exclude_arches + result.only_arches:
        if arch not in {"aarch64", "arm", "x86_64", "i686"}:
            raise RecipeError(f"{path}: unknown architecture {arch!r}")
    return result


def tpip_recipe_mapping(recipe: PackageRecipe, version: str, source_dir_name: str | None = None) -> dict[str, Any]:
    """Render the documented termux-pypi recipe interface."""
    return {
        "metadata": {"name": source_dir_name or recipe.name, "version": version, "download_version": version},
        "build": {
            "system_dependencies": recipe.system_dependencies,
            "exclude_arches": sorted(set(recipe.exclude_arches)),
            "env": recipe.env,
            "pip_args": recipe.pip_args,
            "patches": recipe.patches,
        },
    }
