from __future__ import annotations

import struct
import zipfile
from pathlib import Path

import pytest

from android_wheels.architectures import architectures_from_mapping
from android_wheels.config import load_yaml


@pytest.fixture

def architectures():
    return architectures_from_mapping(load_yaml("config/architectures.yaml"))


def elf_stub(machine: int, extra: bytes = b"") -> bytes:
    ident = bytearray(16)
    ident[:4] = b"\x7fELF"
    ident[4] = 2
    ident[5] = 1
    ident[6] = 1
    header = struct.pack("<HHIQQQIHHHHHH", 3, machine, 1, 0, 0, 0, 0, 64, 56, 0, 64, 0, 0)
    return bytes(ident) + header + extra


def create_wheel(path: Path, machine: int = 183, platform: str = "android_24_arm64_v8a",
                 abi: str = "cp314", pure: bool = False, name: str = "numpy", version: str = "1.0",
                 elf_extra: bytes = b"", extra_member: tuple[str, bytes] | None = None) -> Path:
    interpreter = abi
    filename = f"{name}-{version}-{interpreter}-{abi}-{platform}.whl"
    wheel_path = path / filename
    wheel_path.parent.mkdir(parents=True, exist_ok=True)
    dist_info = f"{name}-{version}.dist-info"
    with zipfile.ZipFile(wheel_path, "w") as archive:
        archive.writestr("numpy/core/_core.so", elf_stub(machine, elf_extra))
        archive.writestr(f"{dist_info}/WHEEL", f"Wheel-Version: 1.0\nRoot-Is-Purelib: {'true' if pure else 'false'}\nTag: {interpreter}-{abi}-{platform}\n")
        archive.writestr(f"{dist_info}/METADATA", f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
        archive.writestr(f"{dist_info}/RECORD", "")
        if extra_member:
            archive.writestr(*extra_member)
    return wheel_path


@pytest.fixture

def wheel_factory():
    return create_wheel
