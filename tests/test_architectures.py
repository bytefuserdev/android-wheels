from android_wheels.architectures import architecture_for_wheel_tag, architectures_from_mapping
from android_wheels.config import load_yaml
import pytest


def test_architecture_mapping_matches_android_abis():
    architectures = architectures_from_mapping(load_yaml("config/architectures.yaml"))
    assert architectures["aarch64"].android_abi == "arm64-v8a"
    assert architectures["arm"].wheel_arch == "armeabi_v7a"
    assert architectures["x86_64"].elf_machine == 62
    assert architectures["i686"].android_abi == "x86"


def test_android_tag_architecture_mapping():
    architectures = architectures_from_mapping(load_yaml("config/architectures.yaml"))
    assert architecture_for_wheel_tag("android_24_i686", architectures) is None
    assert architecture_for_wheel_tag("android_24_x86", architectures).name == "i686"


def test_architecture_configuration_requires_all_four_targets():
    from android_wheels.architectures import architectures_from_mapping

    with pytest.raises(ValueError, match="missing required targets"):
        architectures_from_mapping({"architectures": {"aarch64": {
            "termux_arch": "aarch64", "android_abi": "arm64-v8a", "wheel_arch": "arm64_v8a",
            "docker_platform": "linux/arm64", "elf_machine": 183,
        }}})
