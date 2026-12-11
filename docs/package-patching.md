# Android patch management

## Current implementation: patches are not applied

The recipe model and YAML loader accept a `patches` list, and `tpip_recipe_mapping` can render that list into the documented Termux-PyPI recipe shape. The Android Wheels builder does not call `tpip build`, does not invoke `git apply`, and does not contain patch files or a patch manifest. Instead, `build_in_termux_docker` raises an error when `recipe.patches` is non-empty.

There are no checked-in patch directories. There is no version- or architecture-conditional patch selection, patch ordering, patch checksum, provenance record, or independent patch test command. Do not add a recipe patch expecting it to modify the source.

## Why patches may be needed

The following are general Android/Termux porting concerns, not detected or solved automatically by this repository:

- Bionic does not provide every glibc API or loader behavior expected by Linux-oriented packages.
- Native code must respect the Android API level available to Termux.
- Android/Termux compiler target triples, headers, and package names differ from ordinary Linux.
- Build scripts may assume filesystem paths, process APIs, or system libraries that are unavailable on Android.
- Rust, CMake, Meson, Cython, pybind11, and Fortran build systems may require Android-specific target flags or dependencies.
- A dependency may exist as a Termux package but not as a compatible PyPI wheel.

## Requirements before patch support can be enabled

A future patch implementation should be reviewed as a code feature before recipes use it. At minimum it needs an explicit patch root and allowed relative paths, deterministic ordered application, source digest checks before and after patching, patch SHA-256 and upstream rationale in build metadata, architecture/Python conditions if needed, failure-on-fuzzy or missing application, and tests against clean fixture source trees. It must also distinguish the upstream sdist checksum from the patched source tree that was actually built.

Until those controls exist, the builder’s refusal is the supported behavior. See [security](security.md) and [package recipes](package-recipes.md).
