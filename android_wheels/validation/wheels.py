from __future__ import annotations

import hashlib
import re
from email.parser import BytesParser
from pathlib import PurePosixPath
import struct
import zipfile
from pathlib import Path

from packaging.tags import parse_tag
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

from android_wheels.models import Architecture


class WheelValidationError(ValueError):
    pass


def inspect_elf(data: bytes) -> tuple[int, list[str]]:
    if len(data) < 20 or data[:4] != b"\x7fELF":
        raise WheelValidationError("invalid ELF shared object")
    endian = "<" if data[5] == 1 else ">" if data[5] == 2 else None
    if endian is None:
        raise WheelValidationError("invalid ELF byte order")
    machine = struct.unpack(endian + "H", data[18:20])[0]
    elf_class = data[4]
    if elf_class == 2:
        phoff = struct.unpack(endian + "Q", data[32:40])[0]
        phentsize = struct.unpack(endian + "H", data[54:56])[0]
        phnum = struct.unpack(endian + "H", data[56:58])[0]
        ph_fmt = endian + "IIQQQQQQ"
        dyn_fmt = endian + "qQ"
    elif elf_class == 1:
        phoff = struct.unpack(endian + "I", data[28:32])[0]
        phentsize = struct.unpack(endian + "H", data[42:44])[0]
        phnum = struct.unpack(endian + "H", data[44:46])[0]
        ph_fmt = endian + "IIIIIIII"
        dyn_fmt = endian + "iI"
    else:
        raise WheelValidationError("invalid ELF class")
    loads: list[tuple[int, int, int]] = []
    dynamic: tuple[int, int] | None = None
    expected_ph_size = struct.calcsize(ph_fmt)
    for index in range(phnum):
        start = phoff + index * phentsize
        if start + expected_ph_size > len(data):
            raise WheelValidationError("truncated ELF program headers")
        values = struct.unpack(ph_fmt, data[start:start + expected_ph_size])
        if elf_class == 2:
            p_type, _flags, p_offset, p_vaddr, _paddr, p_filesz, _memsz, _align = values
        else:
            p_type, p_offset, p_vaddr, _paddr, p_filesz, _memsz, _flags, _align = values
        if p_type == 1:
            loads.append((p_vaddr, p_offset, p_filesz))
        elif p_type == 2:
            dynamic = (p_offset, p_filesz)
    needed_offsets: list[int] = []
    strtab_address = None
    if dynamic:
        dyn_size = struct.calcsize(dyn_fmt)
        for offset in range(dynamic[0], min(dynamic[0] + dynamic[1], len(data)), dyn_size):
            tag, value = struct.unpack(dyn_fmt, data[offset:offset + dyn_size])
            if tag == 0:
                break
            if tag == 1:
                needed_offsets.append(value)
            elif tag == 5:
                strtab_address = value
    needed: list[str] = []
    if strtab_address is not None:
        strtab_offset = None
        for virtual, file_offset, file_size in loads:
            if virtual <= strtab_address < virtual + file_size:
                strtab_offset = file_offset + (strtab_address - virtual)
                break
        if strtab_offset is not None:
            for relative in needed_offsets:
                start = strtab_offset + relative
                end = data.find(b"\0", start)
                if end < 0:
                    continue
                needed.append(data[start:end].decode("ascii", errors="replace"))
    return machine, sorted(set(needed))


def validate_wheel(path: str | Path, expected_architecture: Architecture, expected_python_abi: str,
                   android_api_level: int | None = None) -> dict:
    wheel = Path(path)
    if not wheel.is_file() or wheel.suffix != ".whl":
        raise WheelValidationError(f"not a wheel file: {wheel}")
    try:
        name, version, _build, tags = parse_wheel_filename(wheel.name)
        with zipfile.ZipFile(wheel) as archive:
            bad_member = archive.testzip()
            if bad_member:
                raise WheelValidationError(f"corrupt wheel member: {bad_member}")
            members = archive.namelist()
            for member in members:
                member_path = PurePosixPath(member)
                if member_path.is_absolute() or ".." in member_path.parts or "\\" in member:
                    raise WheelValidationError(f"unsafe path in wheel archive: {member}")
            wheel_metadata_files = [item for item in members if item.endswith(".dist-info/WHEEL")]
            if len(wheel_metadata_files) != 1:
                raise WheelValidationError("wheel must contain exactly one .dist-info/WHEEL file")
            wheel_metadata = archive.read(wheel_metadata_files[0]).decode("utf-8", errors="replace")
            wheel_headers = BytesParser().parsebytes(wheel_metadata.encode("utf-8"))
            if str(wheel_headers.get("Root-Is-Purelib", "")).strip().lower() == "true":
                raise WheelValidationError("native package wheel is marked pure Python")
            embedded_tags = set()
            for tag_line in wheel_headers.get_all("Tag", []):
                embedded_tags.update(parse_tag(tag_line))
            if embedded_tags != set(tags):
                raise WheelValidationError("WHEEL metadata tags do not match the wheel filename")
            package_metadata_files = [item for item in members if item.endswith(".dist-info/METADATA")]
            if len(package_metadata_files) != 1:
                raise WheelValidationError("wheel must contain exactly one .dist-info/METADATA file")
            package_metadata = BytesParser().parsebytes(archive.read(package_metadata_files[0]))
            if canonicalize_name(str(package_metadata.get("Name", ""))) != canonicalize_name(str(name)):
                raise WheelValidationError("METADATA package name does not match wheel filename")
            try:
                if Version(str(package_metadata.get("Version", ""))) != version:
                    raise WheelValidationError("METADATA version does not match wheel filename")
            except Exception as exc:
                if isinstance(exc, WheelValidationError):
                    raise
                raise WheelValidationError("invalid Version field in wheel METADATA") from exc
            expected_machine = expected_architecture.elf_machine
            elf_files = []
            shared_libraries: dict[str, list[str]] = {}
            for member in members:
                if not member.endswith(".so") and ".so." not in member:
                    continue
                content = archive.read(member)
                machine, dependencies = inspect_elf(content)
                if machine != expected_machine:
                    raise WheelValidationError(f"{member} ELF machine {machine} does not match {expected_architecture.name}")
                glibc_libraries = {"libc.so.6", "libm.so.6", "libpthread.so.0", "libdl.so.2", "librt.so.1", "libresolv.so.2"}
                if b"GLIBC_" in content or b"/lib/ld-linux" in content or b"ld-linux" in content or glibc_libraries.intersection(dependencies):
                    raise WheelValidationError(f"{member} contains glibc loader/version references")
                elf_files.append(member)
                shared_libraries[member] = dependencies
            if not elf_files:
                raise WheelValidationError("no native ELF shared objects found")
            platform_tags = {tag.platform for tag in tags}
            matching_platforms = [tag for tag in platform_tags if tag.startswith("android_") and tag.endswith("_" + expected_architecture.wheel_arch)]
            if not matching_platforms:
                raise WheelValidationError(f"wheel does not carry the Android tag for {expected_architecture.name}")
            if android_api_level is not None and not any(tag.startswith(f"android_{android_api_level}_") for tag in matching_platforms):
                raise WheelValidationError(f"wheel Android API tag does not match API {android_api_level}")
            abi_tags = {tag.abi for tag in tags}
            if expected_python_abi not in abi_tags:
                raise WheelValidationError(f"wheel ABI {sorted(abi_tags)} does not include {expected_python_abi}")
            if not any(tag.interpreter == expected_python_abi for tag in tags):
                raise WheelValidationError(f"wheel interpreter tag does not include {expected_python_abi}")
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        if isinstance(exc, WheelValidationError):
            raise
        raise WheelValidationError(f"cannot validate {wheel.name}: {exc}") from exc
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    android_api = min((int(match.group(1)) for tag in matching_platforms if (match := re.match(r"android_([0-9]+)_", tag))), default=None)
    return {
        "filename": wheel.name,
        "distribution": str(name),
        "version": str(version),
        "sha256": digest,
        "size_bytes": wheel.stat().st_size,
        "architecture": expected_architecture.name,
        "android_abi": expected_architecture.android_abi,
        "python_abi": expected_python_abi,
        "android_api_level": android_api,
        "elf_files": elf_files,
        "shared_libraries": shared_libraries,
        "platform_tags": sorted(platform_tags),
        "validation": {"archive_integrity": True, "metadata": True, "elf_architecture": True, "bionic_compatible_heuristic": True},
    }
