from __future__ import annotations

from dataclasses import dataclass

from android_wheels.models import PackageRecipe


@dataclass(frozen=True)
class BuildPlan:
    backend: str
    adapter: str
    build_command: tuple[str, ...]
    repair_command: tuple[str, ...]
    native_languages: tuple[str, ...]
    compilers: tuple[str, ...]


class BuildAdapter:
    """A backend-specific plan around Termux's Python packaging tools."""

    backend_names: tuple[str, ...] = ()

    def plan(self, recipe: PackageRecipe, source_path: str, output_dir: str) -> BuildPlan:
        return BuildPlan(
            backend=recipe.build_backend,
            adapter=recipe.build_adapter,
            build_command=("python", "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-w", output_dir, source_path, *recipe.pip_args),
            repair_command=("tpip", "repair", "<wheel>"),
            native_languages=tuple(recipe.native_languages),
            compilers=tuple(recipe.compilers),
        )


class SetuptoolsAdapter(BuildAdapter):
    backend_names = ("setuptools", "setuptools.build_meta", "setuptools.build_meta:__legacy__", "_pyyaml_pep517")


class MaturinAdapter(BuildAdapter):
    backend_names = ("maturin", "maturin.build_backend")


class MesonPythonAdapter(BuildAdapter):
    backend_names = ("meson-python", "mesonpy")


class ScikitBuildAdapter(BuildAdapter):
    backend_names = ("scikit-build-core", "scikit_build_core.build")


class CustomPep517Adapter(BuildAdapter):
    backend_names = ("custom", "unknown")


_ADAPTERS = [SetuptoolsAdapter(), MaturinAdapter(), MesonPythonAdapter(), ScikitBuildAdapter(), CustomPep517Adapter()]


def adapter_for_backend(backend: str) -> BuildAdapter:
    normalized = backend.strip().lower()
    for adapter in _ADAPTERS:
        if normalized in adapter.backend_names:
            return adapter
    if normalized.startswith("setuptools"):
        return SetuptoolsAdapter()
    return CustomPep517Adapter()


def plan_build(recipe: PackageRecipe, source_path: str, output_dir: str) -> BuildPlan:
    return adapter_for_backend(recipe.build_backend).plan(recipe, source_path, output_dir)
