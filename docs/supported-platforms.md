# Supported platforms

“Configured” and “built successfully” are different states. The four architectures below are required by the configuration and wheel validator. This checkout does not yet contain a wheel validated on any of them.

| Matrix key | Termux architecture | Android ABI | Wheel tag suffix | Docker platform | ELF machine |
| --- | --- | --- | --- | --- | ---: |
| `aarch64` | `aarch64` | `arm64-v8a` | `arm64_v8a` | `linux/arm64` | 183 |
| `arm` | `arm` | `armeabi-v7a` | `armeabi_v7a` | `linux/arm/v7` | 40 |
| `x86_64` | `x86_64` | `x86_64` | `x86_64` | `linux/amd64` | 62 |
| `i686` | `i686` | `x86` | `x86` | `linux/386` | 3 |

The source of this mapping is `config/architectures.yaml`; `android_wheels.architectures` validates that all four required keys are present. `metadata/architectures.json` is the readable metadata copy.

## Python and wheel tags

The current code discovers a Termux Python package version and derives a CPython major/minor ABI tag from it. The latest checked-in `metadata/python-versions.json` has an empty `supported` list, so no Python version is currently published as supported by this checkout. See [Python version discovery](python-versions.md).

The build reads Android’s `__ANDROID_API__` macro from the Termux Clang preprocessor and exports `ANDROID_API_LEVEL`. Validation checks that the Android platform tag has the expected architecture and, when the API is in the build report, the same API level.

## Architecture emulation

The build workflow registers QEMU using `aptman/qus` for ARM targets (`aarch64` and `arm`). The validation workflow also registers it before testing artifacts. The `x86_64` and `i686` jobs do not run that QEMU registration step. Docker `--platform` selects the image target; it does not turn an Ubuntu/glibc Python build into an Android build.

## Per-package exclusions

A recipe can exclude architectures or allow only a listed subset. SciPy’s recipe excludes `arm` and `i686`. Those matrix entries are recorded as skipped, not successful. These restrictions are recipe declarations, not independent proof that the other architectures compile.
