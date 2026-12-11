import pytest

from android_wheels.validation.wheels import WheelValidationError, inspect_elf, validate_wheel


def test_native_android_wheel_passes_integrity_abi_arch_and_elf_checks(tmp_path, architectures, wheel_factory):
    wheel = wheel_factory(tmp_path)
    record = validate_wheel(wheel, architectures["aarch64"], "cp314", android_api_level=24)
    assert record["validation"]["archive_integrity"]
    assert record["architecture"] == "aarch64"
    assert record["android_api_level"] == 24
    assert record["shared_libraries"]["numpy/core/_core.so"] == []


def test_wheel_rejects_wrong_machine_and_wrong_android_platform(tmp_path, architectures, wheel_factory):
    wrong_machine = wheel_factory(tmp_path, machine=62, name="badarch")
    with pytest.raises(WheelValidationError, match="ELF machine"):
        validate_wheel(wrong_machine, architectures["aarch64"], "cp314")
    wrong_tag = wheel_factory(tmp_path, platform="manylinux_2_28_aarch64", name="badtag")
    with pytest.raises(WheelValidationError, match="Android tag"):
        validate_wheel(wrong_tag, architectures["aarch64"], "cp314")


def test_wheel_rejects_glibc_reference_and_wrong_api(tmp_path, architectures, wheel_factory):
    glibc_wheel = wheel_factory(tmp_path, name="glibc", elf_extra=b"GLIBC_2.37")
    with pytest.raises(WheelValidationError, match="glibc"):
        validate_wheel(glibc_wheel, architectures["aarch64"], "cp314")
    api_wheel = wheel_factory(tmp_path, name="api")
    with pytest.raises(WheelValidationError, match="API 26"):
        validate_wheel(api_wheel, architectures["aarch64"], "cp314", android_api_level=26)


def test_wheel_rejects_metadata_mismatch_and_unsafe_path(tmp_path, architectures, wheel_factory):
    mismatch = wheel_factory(tmp_path, name="mismatch", extra_member=("mismatch-1.0.dist-info/extra", b"x"))
    import zipfile
    # Build a separate archive with an incorrect METADATA name.
    bad = tmp_path / "badmeta-1.0-cp314-cp314-android_24_arm64_v8a.whl"
    with zipfile.ZipFile(bad, "w") as archive:
        archive.writestr("badmeta-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: cp314-cp314-android_24_arm64_v8a\n")
        archive.writestr("badmeta-1.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: other\nVersion: 1.0\n")
        archive.writestr("x.so", b"not an elf")
    with pytest.raises(WheelValidationError, match="METADATA package name"):
        validate_wheel(bad, architectures["aarch64"], "cp314")
    unsafe = wheel_factory(tmp_path, name="unsafe", extra_member=("../escape", b"x"))
    with pytest.raises(WheelValidationError, match="unsafe path"):
        validate_wheel(unsafe, architectures["aarch64"], "cp314")
