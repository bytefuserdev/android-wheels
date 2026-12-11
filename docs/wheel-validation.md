# Wheel validation

The validator is in `android_wheels/validation/wheels.py`; `scripts/validate_wheels.py` adds Termux installation/import testing and creates validated wheel sidecars or failure records.

## Static checks

For each wheel, the code:

1. Parses the filename with `packaging` and checks the file is a `.whl`.
2. Opens the ZIP, tests member CRCs, and rejects absolute, `..`, or backslash paths.
3. Requires exactly one `.dist-info/WHEEL` and one `.dist-info/METADATA` file.
4. Requires the embedded WHEEL tags to equal the filename tags and `Root-Is-Purelib` not to be true.
5. Compares metadata project name/version with the filename.
6. Reads each `.so`/`.so.*` ELF header, checks the configured machine number, extracts `DT_NEEDED` names when available, and rejects common glibc loader names and `GLIBC_` markers.
7. Requires an Android platform tag with the configured architecture suffix, the requested CPython ABI/interpreter tag, and—when reported by the build—the same Android API level.
8. Requires at least one native ELF shared object and records SHA-256, size, platform tags, ELF files, and dependencies.

## Termux install and import

The workflow installs the wheel using `python -m pip install --no-deps` inside the matching Termux Docker image, then imports the recipe’s configured module names. It uses the build’s image digest when one is recorded. The validation workflow registers QEMU for ARM before processing artifacts.

The test checks only the configured import names. There is no generic package test suite, optional-feature suite, symbol-by-symbol Bionic audit, Android API symbol audit, or device test.

## Status distinctions

- **Built:** pip/repair returned successfully and at least one wheel file was found.
- **Static-valid:** wheel metadata, tag, archive, and selected ELF checks passed.
- **Install/import-valid:** the matching Termux container installed the wheel and imported configured modules.
- **Validated:** all checks above passed and the validator emitted a record eligible for publishing.

A successful compile alone does not produce an archived release. Even the final status is evidence only for the checks run, not universal compatibility on every Android device.

The current metadata contains no validated wheels. See [compatibility](compatibility.md) and [troubleshooting](troubleshooting.md).
