import pytest

from android_wheels.python_support import PythonDetectionError, detect_python_support, parse_python_package_version

BUILD_SH = '''TERMUX_PKG_VERSION=(
  "3.14.10"
  "abc123"
)
'''


def package_index(version="3.14.10-2"):
    return f"Package: python\nVersion: {version}\nArchitecture: aarch64\n\nPackage: bash\nVersion: 5.2\n"


def test_python_version_comes_from_termux_definition_and_current_repo():
    support = detect_python_support(BUILD_SH, {"aarch64": package_index(), "arm": package_index("3.13.7-1")},
                                    "definition", "repo/{arch}", "2026-01-01T00:00:00Z")
    assert support.package_version == "3.14.10"
    assert support.cpython_version == "3.14"
    assert support.abi_tag == "cp314"
    assert support.architectures == ("aarch64",)


def test_detection_fails_if_source_definition_is_not_in_binary_repository():
    with pytest.raises(PythonDetectionError, match="stale"):
        detect_python_support(BUILD_SH, {"aarch64": package_index("3.13.10-1")}, "definition", "repo")


def test_parser_does_not_invent_a_version():
    with pytest.raises(PythonDetectionError):
        parse_python_package_version("TERMUX_PKG_VERSION=latest\n")
