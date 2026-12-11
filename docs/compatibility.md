# Compatibility and current status

## What a wheel targets

Android Wheels aims to archive wheels tagged for Android and the Termux CPython ABI, such as `android_<api>_arm64_v8a`. These are not manylinux wheels. Android uses Bionic libc; ordinary Linux/glibc binaries are not interchangeable with Termux binaries.

## Checked-in support data

At the time of this documentation audit:

- `metadata/python-versions.json` has no supported Python entries.
- `metadata/packages.json` contains candidate names with empty version lists.
- `packages/` contains no package/version archive.
- There is no generated or deployed `simple/` index.
- Docker is unavailable in the current workspace, so no real Termux build or import test has been run here.

Therefore there is no currently installable Android Wheels release to recommend. The four architecture mappings and four recipes are initial project inputs, not a support matrix.

## What validation establishes

The code checks wheel metadata, Android platform and CPython ABI tags, archive paths and CRC, ELF machine IDs, selected glibc markers, and `DT_NEEDED` shared-library names. The workflow then attempts installation and configured imports in a matching Termux Docker image.

Passing these checks establishes that the tested wheel passed those specific checks in that container. It does not establish that every optional feature, device Android version, or runtime path works. The ELF check is heuristic: there is no complete Bionic symbol audit, Android API symbol-version audit, or package-specific runtime suite.

## Package-specific caveats

- SciPy’s recipe excludes `arm` and `i686` and declares Termux package dependencies including `flang`, `libopenblas`, and `python-numpy`.
- PyYAML, pydantic-core, NumPy, and SciPy recipes are marked `reviewed` so release discovery can create review requests. None is marked production-verified because no real wheel is recorded.
- Large AI packages are marked `experimental` in the catalog. That catalog status does not currently gate matrix generation; no recipes for those candidates are present.

See [wheel validation](wheel-validation.md), [package recipes](package-recipes.md), and [installation](installation.md).
