from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Architecture:
    name: str
    termux_arch: str
    android_abi: str
    wheel_arch: str
    docker_platform: str
    elf_machine: int
    docker_security_options: tuple[str, ...] = ()


@dataclass(frozen=True)
class PythonSupport:
    package_version: str
    cpython_version: str
    abi_tag: str
    architectures: tuple[str, ...]
    detected_at: str
    definition_url: str
    repository_url: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["architectures"] = list(self.architectures)
        return data


@dataclass(frozen=True)
class BuildMatrixEntry:
    package: str
    version: str
    python_version: str
    abi_tag: str
    architecture: str
    status: str = "scheduled"
    skip_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PackageRecipe:
    name: str
    archive_name: str
    build_backend: str
    build_adapter: str
    version_constraint: str = ""
    review_status: str = "unreviewed"
    source_dir_name: str = ""
    import_names: list[str] = field(default_factory=list)
    native_languages: list[str] = field(default_factory=list)
    build_dependencies: list[str] = field(default_factory=list)
    runtime_dependencies: list[str] = field(default_factory=list)
    system_dependencies: list[str] = field(default_factory=list)
    compilers: list[str] = field(default_factory=list)
    validation_system_dependencies: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    pip_args: list[str] = field(default_factory=list)
    patches: list[str] = field(default_factory=list)
    exclude_arches: list[str] = field(default_factory=list)
    only_arches: list[str] = field(default_factory=list)
    python_versions: list[str] = field(default_factory=list)
    exclude_python_versions: list[str] = field(default_factory=list)
    priority: int = 0
    experimental: bool = False

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "PackageRecipe":
        build = data.get("build", {})
        allowed = set(cls.__dataclass_fields__)
        values = {key: value for key, value in data.items() if key in allowed}
        values.update({key: value for key, value in build.items() if key in allowed and key not in values})
        values.setdefault("name", data.get("pypi_name", data.get("name", "")))
        values.setdefault("archive_name", data.get("archive_name", values["name"]))
        values.setdefault("build_backend", build.get("backend", data.get("build_backend", "unknown")))
        values.setdefault("build_adapter", build.get("adapter", data.get("build_adapter", "tpip")))
        values.setdefault("version_constraint", data.get("version_constraint", ""))
        values.setdefault("review_status", data.get("review_status", "unreviewed"))
        values.setdefault("source_dir_name", data.get("source_dir_name", values.get("name", "")))
        values.setdefault("import_names", data.get("import_names", []))
        return cls(**values)
