from __future__ import annotations

from typing import Any

from android_wheels.models import Architecture


REQUIRED_ARCHITECTURES = {"aarch64", "arm", "x86_64", "i686"}


def architectures_from_mapping(data: dict[str, Any]) -> dict[str, Architecture]:
    rows = data.get("architectures", {})
    if not isinstance(rows, dict) or not rows:
        raise ValueError("architecture configuration is empty")
    missing = REQUIRED_ARCHITECTURES - set(rows)
    if missing:
        raise ValueError(f"architecture configuration is missing required targets: {sorted(missing)}")
    result: dict[str, Architecture] = {}
    for name, row in rows.items():
        if not isinstance(row, dict):
            raise ValueError(f"architecture {name!r} must be a mapping")
        security_options = row.get("docker_security_options", [])
        if not isinstance(security_options, list) or any(not isinstance(item, str) for item in security_options):
            raise ValueError(f"docker_security_options for {name!r} must be a list of strings")
        try:
            architecture = Architecture(
                name=name,
                termux_arch=str(row["termux_arch"]),
                android_abi=str(row["android_abi"]),
                wheel_arch=str(row["wheel_arch"]),
                docker_platform=str(row["docker_platform"]),
                elf_machine=int(row["elf_machine"]),
                docker_security_options=tuple(security_options),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid architecture configuration for {name!r}: {exc}") from exc
        if architecture.name != name or architecture.termux_arch != name:
            raise ValueError(f"architecture key, name, and Termux architecture must match: {name!r}")
        if (not architecture.android_abi or not architecture.wheel_arch or
                not architecture.docker_platform.startswith("linux/") or architecture.elf_machine <= 0):
            raise ValueError(f"invalid ABI, Docker platform, or ELF machine for {name!r}")
        result[name] = architecture
    return result


def architecture_for_wheel_tag(tag: str, architectures: dict[str, Architecture]) -> Architecture | None:
    for architecture in architectures.values():
        if tag.endswith("_" + architecture.wheel_arch):
            return architecture
    return None
