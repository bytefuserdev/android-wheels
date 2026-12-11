# Troubleshooting

The messages below describe current code paths. Suggestions marked **General diagnostic** are operating checks, not commands implemented by Android Wheels.

## “No Python version is in current detection metadata”

The matrix command requires `metadata/python-versions.json` to contain a supported entry. Run the `Detect Termux Python support` workflow or, on a connected host, `python -m android_wheels.cli detect-python`. The checked-in metadata is currently empty. Do not fill it with a guessed Python version.

A manual override is explicitly test-only and must include one or more `--override-architecture` values. It replaces the current supported list in the metadata file until the next official detection.

## “No matching distribution found” in Termux

Check that a validated wheel exists for the exact package version, CPython ABI, Android API tag, and architecture. A catalog candidate or a recipe is not an available release. The project’s index is not currently hosted. Do not install a Linux wheel by renaming it.

**General diagnostic:** check `python --version`, `python -c 'import sysconfig; print(sysconfig.get_platform())'`, and your Termux architecture, then compare them with the wheel filename and build metadata.

## Docker image or architecture execution failure

The builder resolves an architecture-specific Termux Docker tag, pulls it with `--platform`, records a registry digest, and runs the digest. A missing tag, registry issue, Docker daemon failure, or unavailable target platform stops that build.

**General diagnostic:** on the runner or maintainer host, check `docker info` and `docker image ls`. For ARM workflows, confirm QEMU/binfmt setup completed. This repository uses the `aptman/qus` command documented by the Termux Docker project.

The current workspace used for development has no Docker executable; actual image builds have not been tested here.

## Android API level cannot be determined

The build asks Termux Clang to preprocess an empty C input, resolves `__ANDROID_API__` when it aliases `__ANDROID_MIN_SDK_VERSION__`, and falls back to the API suffix in `clang -dumpmachine`. If none yields a numeric value, the build fails before pip builds the sdist. The builder exports the detected value as `ANDROID_API_LEVEL`; recipes may not override it.

**General diagnostic:** inspect both `clang -dM -E -x c /dev/null` and `clang -dumpmachine` inside the same Termux Docker image. Do not substitute a guessed API level.

## Python version mismatch inside Docker

The container checks `python` major/minor against the matrix request. If they differ, the build stops. Re-run Python detection and inspect the architecture’s official package index. A manual matrix value cannot change the interpreter installed in the container.

## Compiler or missing-library errors

Check the recipe’s `build_dependencies`, `system_dependencies`, compiler declarations, and actual Termux package availability. The builder installs Python dependencies with pip and system packages with `pkg`. The recipe `compilers` field is descriptive; the active install list comes from `system_dependencies` plus the builder’s base packages.

The source inspector does not discover every native library or compiler requirement. Update the reviewed recipe only after checking the source and a real Termux log.

## Recipe mismatch or patch failure

The build rejects a detected backend family that differs from the reviewed recipe and rejects native language extensions missing from `native_languages`. PyYAML’s `_pyyaml_pep517` wrapper is recognized as setuptools. The inspector prefers the shallowest matching manifest in the source archive so nested vendored projects do not normally replace the package-root manifest. Its build-language gate ignores documentation, example, and test directories and reports those languages separately. For another mismatch, inspect the root `pyproject.toml` and confirm the recipe backend family. Any non-empty `patches` field fails explicitly: patch application is not implemented. See [patch management](package-patching.md).

## Wheel validation errors

- **Wrong ABI or Android tag:** compare the filename and embedded `WHEEL` tags with the build report.
- **ELF machine mismatch:** the native `.so` was compiled for another architecture.
- **glibc reference:** the validator found a common glibc marker or loader dependency. Rebuild in Termux Docker; do not rename the wheel.
- **API mismatch:** the wheel’s Android platform tag differs from the API reported by Clang in the build environment.
- **Import failure:** inspect the validation report and Termux installation output. The current import test checks the recipe’s configured import names only.
- **Missing shared library:** inspect the recorded `DT_NEEDED` names and recipe validation dependencies. The static scanner does not resolve all runtime symbols.

## Artifact upload or archive errors

The Git backend rejects files larger than the configured 100,000,000-byte limit and warns for wheels larger than 52,428,800 bytes. Use the configured GitHub Releases backend for oversized wheels if the repository is set up for it. A filename conflict is intentionally refused; it is not a request to overwrite the old artifact.

For a failed or partial build, validated architecture artifacts remain publishable independently. The publisher appends failed attempt records and marks the request `partial` until all currently eligible combinations are validated.

## GitHub Actions permission errors

The discovery workflow needs permission to create pull requests. Python detection and publishing need contents write permission. The workflows declare scoped `GITHUB_TOKEN` permissions; no custom token is expected. Check repository Actions settings and branch protection. See [GitHub Actions](github-actions.md).
