# User guide

This guide explains how to use Android Wheels artifacts once a validated release and an index are available. At present, this repository has no archived wheels and no deployed index.

## Find an available release

Use the deployed package index or the repository metadata:

- `metadata/packages.json` lists candidate names and archived version numbers.
- `packages/<package>/<version>/build-metadata.json` records build attempts and validated artifacts.
- `metadata/builds.json` is a global list of archived build attempts.
- `metadata/python-versions.json` records currently detected Termux Python support and historical detections.

A catalog candidate is not an available wheel. Confirm that a validated attempt exists for your Python ABI and architecture.

## Install from a deployed Android Wheels index

After the maintainers publish a static index, use its actual URL and a version listed there:

```sh
python -m pip install \
  --index-url https://wheels.example.invalid/simple/ \
  --only-binary=:all: \
  package-name==package-version
```

The example domain and names are placeholders. The repository does not currently publish that URL.

`pip` on the target Termux Python must recognize the wheel’s CPython ABI and Android platform tag. Do not add a Linux wheel by renaming it. If pip reports no matching distribution, check the package’s wheel tags, your Termux Python, and your device architecture before attempting a source build.

## Read wheel filenames

A native wheel name has distribution, package version, interpreter, ABI, and platform components. For example, the general form is:

```text
distribution-version-cpXY-cpXY-android_API_ARCH.whl
```

`cpXY` is a placeholder for the detected CPython ABI. `API` is the Android API level encoded by the repaired tag. `ARCH` is one of `arm64_v8a`, `armeabi_v7a`, `x86_64`, or `x86`. Actual filenames must come from archive metadata; this form is not an actual release filename.

## Dependencies and optional features

A wheel passing the current import checks does not prove every optional feature works. Native libraries, optional accelerators, plugins, data files, and runtime-only code paths may need additional validation. Review the package’s build metadata and actual Termux dependencies.

See [package index behavior](package-index.md), [compatibility limits](compatibility.md), and [troubleshooting](troubleshooting.md).
